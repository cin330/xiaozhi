"""robot-server 入口：OTA（HTTP）和 WebSocket 用同一个端口。

用法（在 robot-server/ 目录下）：python main.py [--config config.yaml]
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import logging

import uvicorn
from fastapi import Body, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect

from agent.loop import Agent
from agent.prompts import load_examples
from asr import create_asr
from audio.vad import create_vad_factory
from config import Config, load_config
from llm.router import create_router
from memory.store import Memory
from protocol import ota
from protocol.session import Services, Session
from tts import create_tts

log = logging.getLogger("robot-server")


def build_services(config: Config) -> Services:
    retriever = None
    if config.rag.enabled:
        from rag.retrieve import Retriever

        retriever = Retriever(config)
    agent = Agent(
        config.agent,
        create_router(config.llm),
        Memory(config.path(config.memory.path)),
        retriever,
        load_examples(config.path(config.agent.examples_file)),
    )
    return Services(
        config=config,
        asr=create_asr(config.asr),
        tts=create_tts(config.tts),
        agent=agent,
        vad_factory=create_vad_factory(config.vad, config.path(config.vad.model_path)),
    )


def _is_local(request: Request) -> bool:
    host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host in ("localhost", "testclient")


def create_app(services: Services) -> FastAPI:
    config = services.config
    app = FastAPI(title="robot-server")
    app.include_router(ota.build_router(config))

    async def handle_ws(ws: WebSocket) -> None:
        token = config.server.ws_token
        if token and ws.headers.get("authorization", "") != f"Bearer {token}":
            await ws.close(code=4401)
            return
        await ws.accept()
        session = Session(ws, services, ws.headers.get("device-id", ""), ws.headers.get("client-id", ""))
        services.sessions[session.device_id] = session
        log.info("[%s] connected", session.device_id)
        try:
            await session.run()
        except (WebSocketDisconnect, ConnectionError, asyncio.TimeoutError) as e:
            log.info("[%s] closed: %r", session.device_id, e)
        finally:
            if services.sessions.get(session.device_id) is session:
                del services.sessions[session.device_id]
            log.info("[%s] disconnected", session.device_id)

    app.add_api_websocket_route("/xiaozhi/v1/", handle_ws)
    app.add_api_websocket_route("/xiaozhi/v1", handle_ws)

    # ------------------------------------------------ 只允许本机访问的调试接口（tools/mcp_call.py 用）

    def pick_session(request: Request, device_id: str | None) -> Session:
        if not _is_local(request):
            raise HTTPException(403, "只允许本机访问")
        if device_id:
            session = services.sessions.get(device_id)
        elif len(services.sessions) == 1:
            session = next(iter(services.sessions.values()))
        else:
            session = None
        if session is None:
            raise HTTPException(404, "设备没有连着（先按 BOOT 键或说唤醒词进入对话），或者连着多台要指定 device_id")
        return session

    @app.get("/admin/devices")
    async def devices(request: Request) -> list[dict]:
        if not _is_local(request):
            raise HTTPException(403, "只允许本机访问")
        return [
            {"device_id": s.device_id, "session_id": s.session_id, "tools": [t.name for t in s.mcp.tools]}
            for s in services.sessions.values()
        ]

    @app.post("/admin/tools")
    async def list_tools(request: Request, device_id: str | None = Body(None, embed=True)) -> list[dict]:
        session = pick_session(request, device_id)
        session.touch()
        tools = await session.mcp.list_tools(with_user_tools=True)
        return [{"name": t.name, "description": t.description, "inputSchema": t.input_schema} for t in tools]

    @app.post("/admin/call")
    async def call_tool(
        request: Request,
        name: str = Body(...),
        arguments: dict = Body(default_factory=dict),
        device_id: str | None = Body(None),
    ) -> dict:
        session = pick_session(request, device_id)
        session.touch()
        try:
            text, is_error = await session.mcp.call(name, arguments)
        except asyncio.TimeoutError:
            raise HTTPException(504, "设备没有响应")
        return {"text": text, "is_error": is_error}

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="AI 桌面机器狗电脑端服务")
    parser.add_argument("--config", default=None, help="配置文件，默认 robot-server/config.yaml")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    logging.basicConfig(level=args.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = load_config(args.config)
    services = build_services(config)
    app = create_app(services)
    log.info("OTA 地址：http://<本机 IP>:%d/xiaozhi/ota/", config.server.port)
    uvicorn.run(app, host=config.server.host, port=config.server.port, log_level=args.log_level.lower())


if __name__ == "__main__":
    main()

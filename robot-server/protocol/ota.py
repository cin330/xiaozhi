"""OTA 接口：设备开机先 POST /xiaozhi/ota/，从这里拿 WebSocket 地址（方案第六节、设计框架 4.3、7.7）。

返回里故意不带 mqtt（带了设备就改走 MQTT）和 activation（带了设备会一直等激活码绑定）。
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from config import Config

log = logging.getLogger(__name__)

APP_BIN = "xiaozhi.bin"
APP_SHA = "xiaozhi.elf.sha256"


class FirmwareStore:
    """robot-server/firmware/ 里放 xiaozhi.bin 和 xiaozhi.elf.sha256（build/xiaozhi.elf 的 sha256）。"""

    def __init__(self, directory: Path):
        self.directory = directory

    def pending_update(self, running_elf_sha256: str) -> bool:
        bin_path = self.directory / APP_BIN
        sha_path = self.directory / APP_SHA
        if not running_elf_sha256 or not bin_path.is_file() or not sha_path.is_file():
            return False
        hosted = sha_path.read_text(encoding="utf-8").split()[0].strip().lower()
        return hosted != running_elf_sha256.lower()


def _timezone_offset_minutes() -> int:
    return int(time.localtime().tm_gmtoff // 60)


def build_router(config: Config) -> APIRouter:
    router = APIRouter()
    store = FirmwareStore(config.path(config.firmware.dir))

    @router.get("/xiaozhi/ota/")
    async def ota_health() -> PlainTextResponse:
        return PlainTextResponse("robot-server OTA ok")

    @router.post("/xiaozhi/ota/")
    async def ota(request: Request) -> dict:
        try:
            body = await request.json()
        except ValueError:
            body = {}
        application = body.get("application") or {}
        version = str(application.get("version", ""))
        elf_sha256 = str(application.get("elf_sha256", ""))
        device_id = request.headers.get("Device-Id", "")
        board = (body.get("board") or {}).get("name", "")
        log.info("OTA query from %s board=%s version=%s", device_id, board, version)

        host = request.headers.get("host") or f"{request.url.hostname}:{config.server.port}"
        ws_url = config.server.public_ws_url or f"ws://{host}/xiaozhi/v1/"
        response = {
            # spark_* 是星火的 MQTT broker：小智把 websocket 段的每个键原样存进 NVS，板型代码从那里读。
            # 没配也照发空串，设备上旧的配置会被清掉；NVS 键名最长 15 个字符
            "websocket": {
                "url": ws_url,
                "token": config.server.ws_token,
                "spark_broker": config.spark.mqtt_url,
                "spark_user": config.spark.mqtt_username,
                "spark_pass": config.spark.mqtt_password,
            },
            "server_time": {
                "timestamp": int(time.time() * 1000),
                "timezone_offset": _timezone_offset_minutes(),
            },
            "firmware": {"version": version, "url": ""},
        }
        if store.pending_update(elf_sha256):
            # 用 force 覆盖版本比较，不用每次改小智的 PROJECT_VER；sha256 一样就不会反复升级
            response["firmware"] = {
                "version": version,
                "url": f"http://{host}/firmware/{APP_BIN}",
                "force": 1,
            }
            log.info("Offering firmware update to %s", device_id)
        return response

    @router.get("/firmware/{name}")
    async def firmware(name: str) -> FileResponse:
        if name != APP_BIN:
            raise HTTPException(404)
        path = store.directory / APP_BIN
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="application/octet-stream")

    return router

"""手动调用设备工具，舵机校准用（设计框架第八节第 3 步）。

设备只在对话时连着服务端：先按一下 BOOT 键（或说唤醒词）进入对话，再在 no_voice_close_s 秒内运行。

用法（在 robot-server/ 目录下）：
  python tools/mcp_call.py list                                        # 列出全部工具，含 user-only
  python tools/mcp_call.py call self.robot.move_servo '{"id": 1, "angle": 10}'
  python tools/mcp_call.py call self.robot.set_trim '{"id": 1, "trim": -3}'
  python tools/mcp_call.py call self.robot.get_trims
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request


def post(server: str, path: str, body: dict) -> object:
    request = urllib.request.Request(
        server.rstrip("/") + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        sys.exit(f"{e.code}: {e.read().decode(errors='replace')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="手动调用设备 MCP 工具")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    parser.add_argument("--device", default=None, help="连着多台设备时指定 Device-Id")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    call = sub.add_parser("call")
    call.add_argument("name")
    call.add_argument("arguments", nargs="?", default="{}")
    args = parser.parse_args()

    if args.command == "list":
        for tool in post(args.server, "/admin/tools", {"device_id": args.device}):
            print(f"{tool['name']}\n    {tool['description']}")
    else:
        result = post(args.server, "/admin/call", {
            "name": args.name, "arguments": json.loads(args.arguments), "device_id": args.device,
        })
        print(("失败：" if result["is_error"] else "") + result["text"])


if __name__ == "__main__":
    main()

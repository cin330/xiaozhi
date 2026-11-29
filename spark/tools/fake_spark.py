"""假装星火一号，用 USB 转串口模块测 ESP32 的串口部分（设计框架第八节第 6 步之前）。

接线：USB 转串口的 RX 接 ESP32 GPIO12（TX），TX 接 GPIO13（RX），GND 接 GND，3.3V 电平。
每秒发一次心跳和传感器上报，打印 ESP32 发来的帧并回应答；按回车模拟“有人靠近”。

用法：
  pip install pyserial
  python spark/tools/fake_spark.py --port /dev/ttyUSB0
  python spark/tools/fake_spark.py --selftest          # 只检查帧编码和 shared/spark_proto.h 一致
"""

from __future__ import annotations

import argparse
import random
import struct
import sys
import threading
import time

# 和 shared/spark_proto.h 保持一致
HEAD = b"\xaa\x55"
MAX_DATA = 32
CMD_SENSOR, CMD_EVENT, CMD_IR_SEND, CMD_SENSOR_REQ, CMD_HEARTBEAT = 0x01, 0x02, 0x10, 0x11, 0x7F
EVT_APPROACH = 1
SENSOR_FMT = "<hHHHhh"  # 温度、湿度、光照、接近、俯仰、横滚
IR_FMT = "<BI"


def crc8(data: bytes, crc: int = 0) -> int:
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def encode(cmd: int, data: bytes = b"") -> bytes:
    assert len(data) <= MAX_DATA
    body = bytes([len(data), cmd]) + data
    return HEAD + body + bytes([crc8(body)])


class Parser:
    def __init__(self) -> None:
        self.buf = bytearray()

    def feed(self, chunk: bytes) -> list[tuple[int, bytes]]:
        self.buf += chunk
        frames = []
        while True:
            start = self.buf.find(HEAD)
            if start < 0:
                del self.buf[:-1]
                return frames
            del self.buf[:start]
            if len(self.buf) < 3:
                return frames
            length = self.buf[2]
            if length > MAX_DATA:
                del self.buf[:2]
                continue
            if len(self.buf) < length + 5:
                return frames
            body = bytes(self.buf[2 : 4 + length])
            crc = self.buf[4 + length]
            del self.buf[: length + 5]
            if crc8(body) == crc:
                frames.append((body[1], body[2:]))
            else:
                print("  CRC 错，丢弃一帧")


def selftest() -> None:
    assert crc8(b"123456789") == 0xF4
    frame = encode(CMD_SENSOR, struct.pack(SENSOR_FMT, 235, 410, 320, 12, -15, 30))
    assert frame[:6] == bytes([0xAA, 0x55, 12, CMD_SENSOR, 0xEB, 0x00])
    assert Parser().feed(b"\x00\xaa" + frame) == [(CMD_SENSOR, frame[4:-1])]
    assert encode(CMD_HEARTBEAT) == bytes([0xAA, 0x55, 0, 0x7F, crc8(bytes([0, 0x7F]))])
    print("selftest ok")


def run(port: str) -> None:
    import serial

    ser = serial.Serial(port, 115200, timeout=0.1)
    lock = threading.Lock()

    def send(cmd: int, data: bytes = b"") -> None:
        with lock:
            ser.write(encode(cmd, data))

    def sensor_frame() -> bytes:
        temperature = 230 + random.randint(-5, 5)
        return struct.pack(SENSOR_FMT, temperature, 450, 300, 10, 0, 0)

    def on_enter() -> None:
        for _ in sys.stdin:
            print("→ 有人靠近")
            send(CMD_EVENT, bytes([EVT_APPROACH]))

    threading.Thread(target=on_enter, daemon=True).start()
    parser = Parser()
    last = 0.0
    print(f"已打开 {port}，按回车模拟“有人靠近”，Ctrl+C 退出")
    while True:
        for cmd, data in parser.feed(ser.read(64)):
            if cmd == CMD_HEARTBEAT and not data:
                continue
            if cmd == CMD_IR_SEND and len(data) == 5:
                protocol, code = struct.unpack(IR_FMT, data)
                print(f"← 发射红外 protocol={protocol} code={code:08X}")
                send(CMD_HEARTBEAT, bytes([cmd, 0]))
            elif cmd == CMD_SENSOR_REQ:
                print("← 立即上报传感器")
                send(CMD_SENSOR, sensor_frame())
                send(CMD_HEARTBEAT, bytes([cmd, 0]))
            else:
                print(f"← cmd=0x{cmd:02X} data={data.hex()}")
        if time.monotonic() - last >= 1:
            last = time.monotonic()
            send(CMD_HEARTBEAT)
            send(CMD_SENSOR, sensor_frame())


def main() -> None:
    parser = argparse.ArgumentParser(description="假装星火一号测 ESP32 串口")
    parser.add_argument("--port", help="USB 转串口设备，例如 /dev/ttyUSB0")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
    elif args.port:
        run(args.port)
    else:
        parser.error("要么给 --port，要么 --selftest")


if __name__ == "__main__":
    main()

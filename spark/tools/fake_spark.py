"""假装星火一号，不用星火也能测 ESP32 这边（设计框架第八节第 6 步之前）。

连上和 ESP32 同一个 MQTT broker，按 shared/spark_proto.h 的主题和格式：
每秒发一次传感器数据，打印 ESP32 发来的红外命令；按回车模拟“有人靠近”，输入 NEC:00FF30CF 这样的码值模拟“收到红外”。
退出（或被强行杀掉）后 broker 会替它发遗嘱 "offline"，ESP32 马上把星火标成离线。

用法：
  pip install paho-mqtt
  python spark/tools/fake_spark.py --broker mqtt://192.168.1.20:1883 [--username dog]   # 密码读环境变量 SPARK_MQTT_PASSWORD
  python spark/tools/fake_spark.py --watch --broker ...   # 不假装，只打印 broker 上星火相关的所有消息
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import threading
import time
from urllib.parse import urlparse

import paho.mqtt.client as mqtt

# 和 shared/spark_proto.h 保持一致
TOPIC_SENSOR = "robotdog/spark/sensor"
TOPIC_EVENT = "robotdog/spark/event"
TOPIC_STATUS = "robotdog/spark/status"
TOPIC_IR_SEND = "robotdog/spark/ir_send"
SENSOR_PERIOD_S = 1.0


def sensor_json() -> str:
    return json.dumps({
        "temperature": round(23.0 + random.uniform(-0.5, 0.5), 1),
        "humidity": 45.0, "light": 300, "proximity": 10, "pitch": 0.0, "roll": 0.0,
    }, separators=(",", ":"))


def connect(args: argparse.Namespace, will: bool) -> mqtt.Client:
    url = urlparse(args.broker if "://" in args.broker else "mqtt://" + args.broker)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"fake-spark-{os.getpid()}")
    if args.username:
        client.username_pw_set(args.username, os.environ.get("SPARK_MQTT_PASSWORD", ""))
    if will:
        client.will_set(TOPIC_STATUS, "offline", qos=1, retain=True)
    client.connect(url.hostname, url.port or 1883, keepalive=10)
    return client


def watch(args: argparse.Namespace) -> None:
    client = connect(args, will=False)
    client.on_message = lambda c, u, msg: print(f"{time.strftime('%H:%M:%S')} {msg.topic} {msg.payload.decode(errors='replace')}")
    client.subscribe("robotdog/spark/#")
    client.loop_forever()


def run(args: argparse.Namespace) -> None:
    client = connect(args, will=True)

    def on_connect(c: mqtt.Client, userdata, flags, reason, properties) -> None:
        c.subscribe(TOPIC_IR_SEND)
        c.publish(TOPIC_STATUS, "online", retain=True)

    def on_message(c: mqtt.Client, userdata, msg: mqtt.MQTTMessage) -> None:
        print(f"← 发射红外 {msg.payload.decode(errors='replace')}")

    client.on_connect = on_connect
    client.on_message = on_message
    client.loop_start()
    print(f"已连上 {args.broker}。回车 = 有人靠近，输入 NEC:00FF30CF = 收到红外，Ctrl+C 退出")

    def publish_sensor_forever() -> None:
        while True:
            client.publish(TOPIC_SENSOR, sensor_json())
            time.sleep(SENSOR_PERIOD_S)

    threading.Thread(target=publish_sensor_forever, daemon=True).start()
    try:
        for line in sys.stdin:
            code = line.strip()
            event = {"event": "ir_recv", "code": code} if code else {"event": "approach"}
            client.publish(TOPIC_EVENT, json.dumps(event, separators=(",", ":")))
            print(f"→ {event}")
    except KeyboardInterrupt:
        pass
    # 正常退出也发 offline，和掉线时的遗嘱一样
    client.publish(TOPIC_STATUS, "offline", retain=True).wait_for_publish(2)
    client.disconnect()
    client.loop_stop()


def main() -> None:
    parser = argparse.ArgumentParser(description="假装星火一号，经 MQTT 测 ESP32")
    parser.add_argument("--broker", required=True, help="例如 mqtt://192.168.1.20:1883")
    parser.add_argument("--username", default="")
    parser.add_argument("--watch", action="store_true", help="只打印 robotdog/spark/# 上的消息")
    args = parser.parse_args()
    watch(args) if args.watch else run(args)


if __name__ == "__main__":
    main()

/*
 * 复制一份改名 secrets.h，填上自己的 Wi-Fi 和 MQTT broker。secrets.h 不进 git。
 * broker 要和电脑端 robot-server/config.yaml 的 spark.mqtt_url 是同一个（ESP32 从那里拿地址）。
 */
#ifndef SECRETS_H
#define SECRETS_H

#define SPARK_WIFI_SSID     "your-wifi"
#define SPARK_WIFI_PASSWORD "your-wifi-password"

/* Paho 只认 tcp:// 开头，端口不能省 */
#define SPARK_MQTT_URI      "tcp://192.168.1.20:1883"
#define SPARK_MQTT_USERNAME ""
#define SPARK_MQTT_PASSWORD ""

#endif /* SECRETS_H */

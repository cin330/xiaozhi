/* 星火一号程序的配置。引脚和总线都已对照星火原理图和官方例程（sdk-bsp-stm32f407-spark）。 */
#ifndef APP_CONFIG_H
#define APP_CONFIG_H

/*
 * 和 ESP32 之间走 MQTT（spark_proto.h）：板载 RW007 连 Wi-Fi，再连局域网里的 broker。
 * Wi-Fi 名、密码和 broker 地址、账号在 secrets.h（不进 git），照 secrets.example.h 建一份。
 */
#define MQTT_KEEPALIVE_S 10  /* 星火断电后 broker 大约 1.5 倍这么久发遗嘱 "offline" */
#define MQTT_BUF_SIZE    512 /* 收发缓冲，消息都不到 200 字节 */

/* 板载传感器挂的 I2C 总线（官方例程 03_driver_*）。初始化失败的传感器对应字段一直是 0，不影响其它功能 */
#define SENSOR_I2C_AHT10    "i2c3"
#define SENSOR_I2C_AP3216C  "i2c2"
#define SENSOR_I2C_ICM20608 "i2c2"

#define SENSOR_PERIOD_MS 1000

/* “有人靠近”：接近值连续超过阈值这么久才算，触发后冷却一段时间（ESP32 那边还有 5 分钟的打招呼冷却） */
#define APPROACH_THRESHOLD   200
#define APPROACH_HOLD_MS     500
#define APPROACH_COOLDOWN_MS 10000

#endif /* APP_CONFIG_H */

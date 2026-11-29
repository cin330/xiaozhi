/* 星火一号程序的配置。标“以 BSP 为准”的要对照星火原理图、用户手册和 msh 里 list_device 的输出改。 */
#ifndef APP_CONFIG_H
#define APP_CONFIG_H

/* 和 ESP32 相连的串口：选引到排针的空闲 USART，避开调试串口和板载 Wi-Fi 模块用的那路（以原理图为准） */
#define SPARK_UART_NAME "uart2"

/* 传感器设备名（以 BSP 为准）。找不到的设备对应字段一直是 0，不影响其它功能 */
#define SENSOR_DEV_TEMP  "temp_aht"
#define SENSOR_DEV_HUMI  "humi_aht"
#define SENSOR_DEV_LIGHT "li_ap321"
#define SENSOR_DEV_PROX  "pr_ap321"
#define SENSOR_DEV_ACCE  "acce_icm"

#define SENSOR_PERIOD_MS 1000

/* “有人靠近”：接近值连续超过阈值这么久才算，触发后冷却一段时间（ESP32 那边还有 5 分钟的打招呼冷却） */
#define APPROACH_THRESHOLD   200
#define APPROACH_HOLD_MS     500
#define APPROACH_COOLDOWN_MS 10000

#endif /* APP_CONFIG_H */

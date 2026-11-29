/* 星火一号：传感器、红外，通过串口给 ESP32 用（方案第五节“星火一号程序”、第六节串口协议） */
#include <rtthread.h>

#include "app.h"

#define DBG_TAG "main"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

int main(void) {
    if (comm_init() != RT_EOK) {
        LOG_E("串口初始化失败，检查 app_config.h 里的 SPARK_UART_NAME");
        return -1;
    }
    sensor_init();
    ir_init();
    LOG_I("spark app started");
    return 0;
}

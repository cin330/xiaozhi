/* 星火一号：传感器、红外，通过 MQTT 给 ESP32 用（方案第五节“星火一号程序”、第六节星火协议） */
#include <rtthread.h>

#include "app.h"

#define DBG_TAG "main"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

int main(void) {
    sensor_init();
    ir_init();
    if (comm_init() != RT_EOK) {
        LOG_E("comm 线程起不来");
        return -1;
    }
    LOG_I("spark app started");
    return 0;
}

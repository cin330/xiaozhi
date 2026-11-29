/*
 * 和具体硬件相关的部分都在这个文件里，其它文件只用 app.h 里的接口。
 *
 * 传感器走 RT-Thread 的 sensor 框架（v1 接口：温度、湿度的单位是 0.1，加速度单位是 mg）。
 * 设备名在 app_config.h 里，以 BSP 实际注册的为准；用的 RT-Thread 版本如果是 sensor v2，数据结构要按 v2 改。
 *
 * 红外先留空：星火一号的红外收发管脚和驱动以原理图、用户手册为准，可以先找 RT-Thread 软件包里的红外框架，
 * 接好后实现下面三个 port_ir_* 函数（NEC 码值按 spark_ir_t.code 的 32 位整体收发）。
 */
#include <math.h>
#include <rtdevice.h>
#include <rtthread.h>

#include "app.h"
#include "app_config.h"

#define DBG_TAG "port"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

#ifdef RT_USING_SENSOR
#include <sensor.h>

static rt_device_t temp_dev, humi_dev, light_dev, prox_dev, acce_dev;

static rt_device_t open_sensor(const char* name) {
    rt_device_t dev = rt_device_find(name);
    if (dev == RT_NULL || rt_device_open(dev, RT_DEVICE_FLAG_RDONLY) != RT_EOK) {
        LOG_W("sensor %s not available", name);
        return RT_NULL;
    }
    return dev;
}

static rt_bool_t read_sensor(rt_device_t dev, struct rt_sensor_data* data) {
    return dev != RT_NULL && rt_device_read(dev, 0, data, 1) == 1;
}

int port_sensor_init(void) {
    temp_dev = open_sensor(SENSOR_DEV_TEMP);
    humi_dev = open_sensor(SENSOR_DEV_HUMI);
    light_dev = open_sensor(SENSOR_DEV_LIGHT);
    prox_dev = open_sensor(SENSOR_DEV_PROX);
    acce_dev = open_sensor(SENSOR_DEV_ACCE);
    return RT_EOK;
}

void port_sensor_read(spark_sensor_t* out) {
    struct rt_sensor_data data;
    if (read_sensor(temp_dev, &data)) {
        out->temperature = (int16_t)data.data.temp; /* 0.1℃ */
    }
    if (read_sensor(humi_dev, &data)) {
        out->humidity = (uint16_t)data.data.humi; /* 0.1% */
    }
    if (read_sensor(light_dev, &data)) {
        out->light = (uint16_t)data.data.light;
    }
    if (read_sensor(prox_dev, &data)) {
        out->proximity = (uint16_t)data.data.proximity;
    }
    if (read_sensor(acce_dev, &data)) {
        /* 星火放在狗身外面，这里是星火自己的姿态（方案第五节） */
        float x = (float)data.data.acce.x;
        float y = (float)data.data.acce.y;
        float z = (float)data.data.acce.z;
        float pitch = atan2f(-x, sqrtf(y * y + z * z)) * 180.0f / 3.14159265f;
        float roll = atan2f(y, z) * 180.0f / 3.14159265f;
        out->pitch = (int16_t)(pitch * 10);
        out->roll = (int16_t)(roll * 10);
    }
}
#else
int port_sensor_init(void) {
    LOG_W("RT_USING_SENSOR 没开，传感器数据全是 0");
    return -RT_ERROR;
}

void port_sensor_read(spark_sensor_t* out) { (void)out; }
#endif

int port_ir_init(void) { return -RT_ENOSYS; }

int port_ir_receive(spark_ir_t* out, rt_int32_t timeout_ms) {
    (void)out;
    rt_thread_mdelay(timeout_ms);
    return -RT_ENOSYS;
}

int port_ir_send(const spark_ir_t* ir) {
    (void)ir;
    return -RT_ENOSYS;
}

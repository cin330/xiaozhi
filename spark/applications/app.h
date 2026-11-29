#ifndef APP_H
#define APP_H

#include <rtthread.h>

#include "spark_proto.h"

/* 毫秒时间戳，允许回绕 */
static inline uint32_t app_millis(void) {
    return (uint32_t)((rt_uint64_t)rt_tick_get() * 1000 / RT_TICK_PER_SECOND);
}

/* sensor 线程：每秒读一次传感器，检测“有人靠近” */
int sensor_init(void);
void sensor_get(spark_sensor_t* out);

/* ir 线程：收红外码上报；按 ESP32 的命令发射 */
int ir_init(void);
int ir_request_send(const spark_ir_t* ir);

/* comm 线程：串口收发、心跳、定时上报 */
int comm_init(void);
int comm_send(uint8_t cmd, const void* data, uint8_t len);
void comm_send_event(uint8_t event, const void* extra, uint8_t extra_len);

/* 和具体硬件相关的部分，见 board_port.c */
int port_sensor_init(void);
void port_sensor_read(spark_sensor_t* out);
int port_ir_init(void);
int port_ir_receive(spark_ir_t* out, rt_int32_t timeout_ms); /* 收到返回 RT_EOK */
int port_ir_send(const spark_ir_t* ir);

#endif /* APP_H */

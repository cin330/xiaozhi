/* comm 线程：按 spark_proto.h 收发串口帧、校验 CRC、每秒发心跳和传感器上报 */
#include <rtdevice.h>
#include <rtthread.h>

#include "app.h"
#include "app_config.h"

#define DBG_TAG "comm"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

static rt_device_t uart;
static struct rt_semaphore rx_sem;
static struct rt_mutex tx_lock;
static spark_parser_t parser;
static volatile uint32_t last_rx_ms;
static volatile rt_bool_t esp_online;

static rt_err_t on_rx(rt_device_t dev, rt_size_t size) {
    (void)dev;
    (void)size;
    rt_sem_release(&rx_sem);
    return RT_EOK;
}

int comm_send(uint8_t cmd, const void* data, uint8_t len) {
    uint8_t frame[SPARK_MAX_FRAME];
    size_t n = spark_encode(cmd, data, len, frame);
    if (n == 0 || uart == RT_NULL) {
        return -RT_ERROR;
    }
    rt_mutex_take(&tx_lock, RT_WAITING_FOREVER);
    rt_size_t written = rt_device_write(uart, 0, frame, n);
    rt_mutex_release(&tx_lock);
    return written == n ? RT_EOK : -RT_ERROR;
}

void comm_send_event(uint8_t event, const void* extra, uint8_t extra_len) {
    uint8_t data[SPARK_MAX_DATA];
    if (extra_len + 1 > SPARK_MAX_DATA) {
        return;
    }
    data[0] = event;
    if (extra_len > 0) {
        rt_memcpy(data + 1, extra, extra_len);
    }
    comm_send(SPARK_CMD_EVENT, data, (uint8_t)(extra_len + 1));
}

static void send_ack(uint8_t cmd, uint8_t status) {
    spark_ack_t ack = {cmd, status};
    comm_send(SPARK_CMD_HEARTBEAT, &ack, sizeof(ack));
}

static void send_sensor(void) {
    spark_sensor_t s;
    sensor_get(&s);
    comm_send(SPARK_CMD_SENSOR, &s, sizeof(s));
}

static void handle_frame(uint8_t cmd, const uint8_t* data, uint8_t len) {
    switch (cmd) {
        case SPARK_CMD_IR_SEND:
            if (len == sizeof(spark_ir_t)) {
                spark_ir_t ir;
                rt_memcpy(&ir, data, sizeof(ir));
                send_ack(cmd, ir_request_send(&ir) == RT_EOK ? 0 : 1);
            } else {
                send_ack(cmd, 2);
            }
            break;
        case SPARK_CMD_SENSOR_REQ:
            send_sensor();
            send_ack(cmd, 0);
            break;
        case SPARK_CMD_HEARTBEAT:
            break; /* 收到任何合法帧都已经刷新了 last_rx_ms */
        default:
            LOG_W("unknown cmd 0x%02X", cmd);
            break;
    }
}

static void comm_thread(void* parameter) {
    (void)parameter;
    uint32_t last_report = 0;
    uint8_t ch;
    while (1) {
        rt_sem_take(&rx_sem, rt_tick_from_millisecond(100));
        while (rt_device_read(uart, -1, &ch, 1) == 1) {
            int result = spark_parser_feed(&parser, ch, app_millis());
            if (result == 1) {
                last_rx_ms = app_millis();
                handle_frame(parser.cmd, parser.data, parser.len);
            } else if (result < 0) {
                LOG_W("dropped a bad frame");
            }
        }

        uint32_t now = app_millis();
        rt_bool_t online = last_rx_ms != 0 && now - last_rx_ms < SPARK_OFFLINE_MS;
        if (online != esp_online) {
            esp_online = online;
            LOG_I("ESP32 %s", online ? "online" : "offline");
        }
        /* ESP32 离线时照样发，它上线后马上就有数据 */
        if (now - last_report >= SPARK_HEARTBEAT_MS) {
            last_report = now;
            comm_send(SPARK_CMD_HEARTBEAT, RT_NULL, 0);
            send_sensor();
        }
    }
}

int comm_init(void) {
    uart = rt_device_find(SPARK_UART_NAME);
    if (uart == RT_NULL) {
        LOG_E("can't find %s", SPARK_UART_NAME);
        return -RT_ERROR;
    }
    struct serial_configure config = RT_SERIAL_CONFIG_DEFAULT;
    config.baud_rate = SPARK_BAUDRATE;
    rt_device_control(uart, RT_DEVICE_CTRL_CONFIG, &config);

    rt_sem_init(&rx_sem, "comm_rx", 0, RT_IPC_FLAG_FIFO);
    rt_mutex_init(&tx_lock, "comm_tx", RT_IPC_FLAG_PRIO);
    spark_parser_reset(&parser);

    if (rt_device_open(uart, RT_DEVICE_FLAG_INT_RX) != RT_EOK) {
        LOG_E("can't open %s", SPARK_UART_NAME);
        return -RT_ERROR;
    }
    rt_device_set_rx_indicate(uart, on_rx);

    rt_thread_t thread = rt_thread_create("comm", comm_thread, RT_NULL, 2048, 10, 10);
    if (thread == RT_NULL) {
        return -RT_ENOMEM;
    }
    rt_thread_startup(thread);
    return RT_EOK;
}

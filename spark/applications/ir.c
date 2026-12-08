/* ir 线程：收到红外码就上报给 ESP32；ESP32 让发射时从邮箱里取出来发 */
#include <rtthread.h>

#include "app.h"

#define DBG_TAG "ir"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

#define IR_QUEUE_LEN 4

static struct rt_messagequeue send_queue;
static uint8_t send_pool[IR_QUEUE_LEN * (sizeof(spark_ir_t) + sizeof(void*))];
static rt_bool_t ready;

int ir_request_send(const spark_ir_t* ir) {
    if (!ready) {
        return -RT_ERROR;
    }
    return rt_mq_send(&send_queue, ir, sizeof(*ir)) == RT_EOK ? RT_EOK : -RT_EFULL;
}

static void ir_thread(void* parameter) {
    (void)parameter;
    spark_ir_t ir;
    while (1) {
        while (rt_mq_recv(&send_queue, &ir, sizeof(ir), 0) > 0) {
            if (port_ir_send(&ir) != RT_EOK) {
                LOG_W("send failed: protocol %d code %08X", ir.protocol, (unsigned)ir.code);
            }
        }
        if (port_ir_receive(&ir, 50) == RT_EOK) {
            char code[16];
            spark_ir_format(&ir, code, sizeof(code));
            LOG_I("received: %s", code);
            comm_send_event(SPARK_EVT_IR_RECV, code);
        }
    }
}

int ir_init(void) {
    if (port_ir_init() != RT_EOK) {
        LOG_W("红外没有启用，ir_send 会返回失败");
        return -RT_ERROR;
    }
    rt_mq_init(&send_queue, "ir_send", send_pool, sizeof(spark_ir_t), sizeof(send_pool), RT_IPC_FLAG_FIFO);
    rt_thread_t thread = rt_thread_create("ir", ir_thread, RT_NULL, 1536, 12, 10);
    if (thread == RT_NULL) {
        return -RT_ENOMEM;
    }
    ready = RT_TRUE;
    rt_thread_startup(thread);
    return RT_EOK;
}

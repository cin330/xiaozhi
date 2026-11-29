/* sensor 线程：每秒读一次温湿度、光照和接近、六轴；接近值持续超阈值时报“有人靠近” */
#include <rtthread.h>

#include "app.h"
#include "app_config.h"

#define DBG_TAG "sensor"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

static struct rt_mutex lock;
static spark_sensor_t latest;

void sensor_get(spark_sensor_t* out) {
    rt_mutex_take(&lock, RT_WAITING_FOREVER);
    *out = latest;
    rt_mutex_release(&lock);
}

static void sensor_thread(void* parameter) {
    (void)parameter;
    uint32_t near_since = 0;
    uint32_t last_event = 0;
    rt_bool_t reported = RT_FALSE;
    while (1) {
        spark_sensor_t s = {0};
        port_sensor_read(&s);
        rt_mutex_take(&lock, RT_WAITING_FOREVER);
        latest = s;
        rt_mutex_release(&lock);

        uint32_t now = app_millis();
        if (s.proximity >= APPROACH_THRESHOLD) {
            if (near_since == 0) {
                near_since = now;
            }
            rt_bool_t held = now - near_since >= APPROACH_HOLD_MS;
            rt_bool_t cooled = last_event == 0 || now - last_event >= APPROACH_COOLDOWN_MS;
            if (held && cooled && !reported) {
                LOG_I("approach, proximity=%d", s.proximity);
                comm_send_event(SPARK_EVT_APPROACH, RT_NULL, 0);
                last_event = now;
                reported = RT_TRUE;  /* 人走开之前不重复报 */
            }
        } else {
            near_since = 0;
            reported = RT_FALSE;
        }
        rt_thread_mdelay(SENSOR_PERIOD_MS);
    }
}

int sensor_init(void) {
    rt_mutex_init(&lock, "sensor", RT_IPC_FLAG_PRIO);
    port_sensor_init();
    rt_thread_t thread = rt_thread_create("sensor", sensor_thread, RT_NULL, 2048, 15, 10);
    if (thread == RT_NULL) {
        return -RT_ENOMEM;
    }
    rt_thread_startup(thread);
    return RT_EOK;
}

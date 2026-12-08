/*
 * 和具体硬件相关的部分都在这个文件里，其它文件只用 app.h 里的接口。
 *
 * 传感器和红外都照官方例程（sdk-bsp-stm32f407-spark 的 03_driver_*、02_basic_ir）直接调软件包接口，
 * 不走 sensor 框架（官方工程里没人注册 sensor 设备）：
 * - 温湿度 AHT21：aht10 软件包，软件 I2C3（PE0 SCL / PE1 SDA）
 * - 光照和接近 AP3216C、六轴 ICM20608：ap3216c、icm20608 软件包，软件 I2C2（PF1 SCL / PF0 SDA）
 * - 红外：infrared 软件包的 NEC 编解码，发射 PB1（PWM3 通道 4），接收 PF8
 * 哪个软件包没打开，对应字段就一直是 0，红外函数返回失败，不影响其它功能。
 */
#include <math.h>
#include <rtdevice.h>
#include <rtthread.h>

#include "app.h"
#include "app_config.h"

#define DBG_TAG "port"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

#ifdef PKG_USING_AHT10
#include <aht10.h>
static aht10_device_t aht10;
#endif
#ifdef PKG_USING_AP3216C
#include <ap3216c.h>
static ap3216c_device_t ap3216c;
#endif
#ifdef PKG_USING_ICM20608
#include <icm20608.h>
static icm20608_device_t icm20608;
#endif

int port_sensor_init(void) {
#ifdef PKG_USING_AHT10
    aht10 = aht10_init(SENSOR_I2C_AHT10);
    if (aht10 == RT_NULL) {
        LOG_W("aht10 init failed on %s", SENSOR_I2C_AHT10);
    }
#endif
#ifdef PKG_USING_AP3216C
    ap3216c = ap3216c_init(SENSOR_I2C_AP3216C);
    if (ap3216c == RT_NULL) {
        LOG_W("ap3216c init failed on %s", SENSOR_I2C_AP3216C);
    }
#endif
#ifdef PKG_USING_ICM20608
    /* 不做零值校准：校准会把重力也减掉，算出来的姿态就不对了 */
    icm20608 = icm20608_init(SENSOR_I2C_ICM20608);
    if (icm20608 == RT_NULL) {
        LOG_W("icm20608 init failed on %s", SENSOR_I2C_ICM20608);
    }
#endif
    return RT_EOK;
}

void port_sensor_read(spark_sensor_t* out) {
#ifdef PKG_USING_AHT10
    if (aht10 != RT_NULL) {
        out->temperature = (int16_t)lroundf(aht10_read_temperature(aht10) * 10); /* 0.1℃ */
        out->humidity = (uint16_t)lroundf(aht10_read_humidity(aht10) * 10);      /* 0.1% */
    }
#endif
#ifdef PKG_USING_AP3216C
    if (ap3216c != RT_NULL) {
        float lux = ap3216c_read_ambient_light(ap3216c);
        out->light = lux >= 65535.0f ? 65535 : (uint16_t)lux;
        out->proximity = ap3216c_read_ps_data(ap3216c); /* 0～1023，越近越大 */
    }
#endif
#ifdef PKG_USING_ICM20608
    rt_int16_t ax, ay, az;
    if (icm20608 != RT_NULL && icm20608_get_accel(icm20608, &ax, &ay, &az) == RT_EOK) {
        /* 星火放在狗身外面，这里是星火自己的姿态（方案第五节）。只用比例，单位无所谓 */
        float x = ax, y = ay, z = az;
        float pitch = atan2f(-x, sqrtf(y * y + z * z)) * 180.0f / 3.14159265f;
        float roll = atan2f(y, z) * 180.0f / 3.14159265f;
        out->pitch = (int16_t)(pitch * 10);
        out->roll = (int16_t)(roll * 10);
    }
#endif
}

#ifdef PKG_USING_INFRARED
#include <infrared.h>

#define IR_POLL_MS 10

int port_ir_init(void) { return ir_select_decoder("nec"); }

/* infrared_read 不阻塞，这里每 10ms 查一次，直到超时。按住遥控器时的重复帧不上报 */
int port_ir_receive(spark_ir_t* out, rt_int32_t timeout_ms) {
    struct infrared_decoder_data data;
    for (rt_int32_t waited = 0;; waited += IR_POLL_MS) {
        while (infrared_read("nec", &data) == RT_EOK) {
            if (!data.data.nec.repeat) {
                uint8_t addr = data.data.nec.addr;
                uint8_t key = data.data.nec.key;
                /* 和软件包发射时拼的顺序一样：地址、地址反码、键值、键值反码 */
                out->protocol = SPARK_IR_NEC;
                out->code = ((uint32_t)addr << 24) | ((uint32_t)(uint8_t)~addr << 16) |
                            ((uint32_t)key << 8) | (uint8_t)~key;
                return RT_EOK;
            }
        }
        if (waited >= timeout_ms) {
            return -RT_ETIMEOUT;
        }
        rt_thread_mdelay(IR_POLL_MS);
    }
}

int port_ir_send(const spark_ir_t* ir) {
    if (ir->protocol != SPARK_IR_NEC) {
        return -RT_EINVAL;
    }
    uint8_t addr = (uint8_t)(ir->code >> 24);
    uint8_t key = (uint8_t)(ir->code >> 8);
    /* 软件包只支持标准 NEC（第 2、4 字节是反码），扩展 NEC 的 16 位地址发不出来 */
    if ((uint8_t)(ir->code >> 16) != (uint8_t)~addr || (uint8_t)ir->code != (uint8_t)~key) {
        return -RT_EINVAL;
    }
    struct infrared_decoder_data data;
    data.data.nec.addr = addr;
    data.data.nec.key = key;
    data.data.nec.repeat = 0;
    return infrared_write("nec", &data);
}
#else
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
#endif

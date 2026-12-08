/*
 * 机器狗程序在官方例程 05_iot_mqtt（RW007 Wi-Fi + Paho MQTT）的配置之上多开的选项。
 * make_project.sh 会把这一段原样插到生成工程的 rtconfig.h 末尾（#endif 之前）。
 * 用 RT-Thread Studio 或 env 的 menuconfig 时，按下面的注释在图形界面里勾选同样的选项。
 */

/* 例程打开了 MQTT 的调试日志，每个包都打印，关掉 */
#undef MQTT_DEBUG

/* 软件 I2C：Hardware Drivers Config → On-chip Peripheral → I2C，引脚号 = 端口序号 × 16 + 脚号 */
#define RT_USING_I2C
#define RT_USING_I2C_BITOPS
#define BSP_USING_I2C
#define BSP_USING_I2C2
#define BSP_I2C2_SCL_PIN 81 /* PF1 */
#define BSP_I2C2_SDA_PIN 80 /* PF0 */
#define BSP_USING_I2C3
#define BSP_I2C3_SCL_PIN 64 /* PE0 */
#define BSP_I2C3_SDA_PIN 65 /* PE1 */

/* sensor 框架：我们不用，但 aht10、ap3216c 软件包里带的适配文件要它才编得过（官方 03_driver_* 例程也开着） */
#define RT_USING_SENSOR
#define RT_USING_SENSOR_CMD

/* 温湿度 AHT21：Onboard Peripheral → Enable AHT21(i2c3) */
#define BSP_USING_AHT21
#define PKG_USING_AHT10
#define PKG_USING_AHT10_LATEST_VERSION

/* 光照和接近 AP3216C、六轴 ICM20608：Onboard Peripheral → Enable AP3216C(i2c2)、Enable ICM20608(i2c2) */
#define BSP_USING_AP3216C
#define PKG_USING_AP3216C
#define PKG_USING_AP3216C_V200
#define BSP_USING_ICM20608
#define PKG_USING_ICM20608
#define PKG_USING_ICM20608_V100

/* 红外（照 02_basic_ir）：软件包 infrared，发射 PB1 = pwm3 通道 4 + timer13，接收 PF8（引脚号 88）+ timer14 */
#define RT_USING_HWTIMER
#define RT_USING_PWM
#define BSP_USING_TIM
#define BSP_USING_TIM13
#define BSP_USING_TIM14
#define BSP_USING_PWM
#define BSP_USING_PWM3
#define BSP_USING_PWM3_CH4
#define PKG_USING_INFRARED
#define INFRARED_NEC_DECODER
#define NEC_DEVIATION 100
#define PKG_USING_DRV_INFRARED
#define INFRARED_SEND
#define INFRARED_SEND_PWM "pwm3"
#define INFRARED_PWM_DEV_CHANNEL 4
#define INFRARED_SEND_HWTIMER "timer13"
#define INFRARED_MAX_SEND_SIZE 1000
#define INFRARED_RECEIVE
#define INFRARED_RECEIVE_PIN 88
#define INFRARED_RECEIVE_HWTIMER "timer14"
#define PKG_USING_INFRARED_V011

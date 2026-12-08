# 星火一号程序（可选）

星火一号（STM32F407 + RT-Thread）读传感器、收发红外，经 Wi-Fi 和 MQTT 给 ESP32 用，两者之间不接线。不开星火，机器狗照样能说话和动作。
主题和消息格式见《最终方案》第六节和 `shared/spark_proto.h`。

**状态**：能用官方 BSP 编译通过（GCC 10.3，我们自己的文件开 `-Wall -Wextra` 没有警告）。`tools/fake_spark.py` 已经和本机的 mosquitto 联调过；星火程序本身还没在板子上跑过。
引脚、总线和驱动都对照了原理图（`星火1号开发板原理图_V1_0.pdf`）和官方例程 [sdk-bsp-stm32f407-spark](https://github.com/RT-Thread-Studio/sdk-bsp-stm32f407-spark)。

## 硬件对应

| 功能 | 星火上的资源 | 依据 |
| --- | --- | --- |
| Wi-Fi 和 MQTT | 板载 RW007（SPI2），Paho MQTT 软件包 | 例程 05_iot_mqtt |
| 温湿度 AHT21 | 软件 I2C3（PE0 SCL、PE1 SDA），aht10 软件包 | 例程 03_driver_temp_humi |
| 光照和接近 AP3216C | 软件 I2C2（PF1 SCL、PF0 SDA），ap3216c 软件包 | 例程 03_driver_als_ps |
| 六轴 ICM20608 | 和 AP3216C 共用软件 I2C2，icm20608 软件包 | 例程 03_driver_axis |
| 红外 | 发射 PB1（pwm3 通道 4 + timer13），接收 PF8（timer14），infrared 软件包，只支持标准 NEC | 例程 02_basic_ir |
| msh 控制台 | uart1，ST-Link 虚拟串口，115200 8N1 | BSP 默认 |

## 配置

照 `applications/secrets.example.h` 复制一份 `applications/secrets.h`（不进 git），填：

- Wi-Fi 名和密码（RW007 只支持 2.4GHz）；
- MQTT broker：`tcp://地址:端口`，用户名、密码。要和电脑端 `robot-server/config.yaml` 里 `spark.mqtt_url` 是同一个 broker（ESP32 经 OTA 从那里拿地址）。

## 编译（Linux 命令行）

第一次要准备三样东西，都放在 `~/rtt/` 下（这台机器上已经装好）：

```bash
mkdir -p ~/rtt/toolchain && cd ~/rtt
git clone --depth 1 https://github.com/RT-Thread-Studio/sdk-bsp-stm32f407-spark.git
curl -L -o toolchain/gcc-arm.tar.bz2 https://developer.arm.com/-/media/Files/downloads/gnu-rm/10.3-2021.10/gcc-arm-none-eabi-10.3-2021.10-x86_64-linux.tar.bz2
tar xjf toolchain/gcc-arm.tar.bz2 -C toolchain && rm toolchain/gcc-arm.tar.bz2
python3 -m venv venv && venv/bin/pip install scons==4.4.0
```

SCons 要用 4.4.0：BSP 里 RT-Thread 4.1.1 的构建脚本和 4.5 以后的 SCons 不兼容（报 `can only concatenate deque`）。

以后每次改了 `applications/`、`secrets.h` 或 `project/rtconfig_robot.h`，运行：

```bash
spark/tools/make_project.sh
```

它以官方例程 `05_iot_mqtt` 为底（RW007 + Paho MQTT），拷进 icm20608、aht10、ap3216c、infrared 四个软件包，把 `project/rtconfig_robot.h` 插到 `rtconfig.h` 末尾，换上我们的 `applications/` 和 `secrets.h`，再用 scons 编译。
产物是 `~/rtt/sdk-bsp-stm32f407-spark/projects/robot_spark/rtthread.bin`。生成的工程每次都会整个重建，不要在里面改代码。

用 RT-Thread Studio 也可以：照着 `05_iot_mqtt` 建工程，在 RT-Thread Settings 里按 `project/rtconfig_robot.h` 每段的注释勾选同样的选项（I2C2/I2C3、AHT21、AP3216C、ICM20608、sensor 框架、infrared 软件包和它的引脚、定时器），再把 `applications/` 下的文件复制进去。

## 烧录和自检

1. 星火的 ST-Link USB 口接电脑，会出现一个叫 RT-SPARK 的盘，把 `rtthread.bin` 拖进去，板子会自动重启。
2. 串口工具打开 ST-Link 的虚拟串口（`/dev/ttyACM*`，115200 8N1），按复位依次看到 `spark app started`、`wifi ... ready`、`MQTT online`。传感器初始化失败会打印 `... init failed on i2cX`；Wi-Fi 连不上会每 5 秒重试一次。
3. msh 里敲 `spark_sensor` 看最近一次读数；手靠近 AP3216C 时接近值（0～1023）变大。敲 `free` 看剩余内存。
4. 电脑上 `python spark/tools/fake_spark.py --watch --broker mqtt://<broker>:1883` 能看到每秒一条 sensor 消息，status 是 online。
5. ESP32 开机后日志出现 `SparkLink: Broker connected` 和 `Spark online`。

## 文件

| 文件 | 内容 |
| --- | --- |
| `applications/main.c` | 启动三个线程 |
| `applications/comm.c` | 连 Wi-Fi 和 broker，每秒发传感器数据，发事件，收红外命令，遗嘱 |
| `applications/sensor.c` | 每秒读一次传感器；接近值持续超过阈值时报“有人靠近”；msh 命令 `spark_sensor` |
| `applications/ir.c` | 收到红外码上报；按 ESP32 的命令发射 |
| `applications/board_port.c` | 和硬件相关的部分：三个传感器软件包和红外软件包的调用 |
| `applications/app_config.h` | MQTT 参数、传感器所在的 I2C 总线、阈值 |
| `applications/secrets.example.h` | Wi-Fi 和 broker 账号的模板，复制成 `secrets.h` |
| `applications/spark_proto.h` | `shared/spark_proto.h` 的拷贝，改动时三处一起改 |
| `project/rtconfig_robot.h` | 在 05_iot_mqtt 的配置之上多开的选项 |
| `tools/make_project.sh` | 拼工程并编译 |
| `tools/fake_spark.py` | 没有星火时假装星火；`--watch` 只看 broker 上的消息（要 `pip install paho-mqtt`） |

## 还要做

- 上板验证：Wi-Fi 和 MQTT 连接、传感器读数、红外收发、剩余内存。
- `APPROACH_THRESHOLD`（`app_config.h`）按实测的接近值调。
- 红外码值格式是 `NEC:地址 地址反码 键值 键值反码`（例如 `NEC:00FF30CF`），和软件包的拼法一致；扩展 NEC（16 位地址）的遥控器发不出来，收到时也会被软件包丢掉。

## 不开星火先测 ESP32 这边

```bash
pip install paho-mqtt
python spark/tools/fake_spark.py --broker mqtt://192.168.1.20:1883 --username <账号>   # 密码读环境变量 SPARK_MQTT_PASSWORD
```

每秒发一条传感器数据；回车模拟“有人靠近”，输入 `NEC:00FF30CF` 模拟“收到红外”，ESP32 让发射的红外码会打印出来。退出后 ESP32 马上把星火标成离线。

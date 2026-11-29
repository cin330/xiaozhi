# 星火一号程序（可选）

星火一号（STM32F407 + RT-Thread）读传感器、收发红外，通过串口给 ESP32 用。不接它，机器狗照样能说话和动作。
串口帧格式见《最终方案》第六节和 `shared/spark_proto.h`。

**状态**：代码写完了但还没编译过（开发机上没有 ARM 工具链），和硬件相关的部分要对照星火的原理图和用户手册改。

## 建工程

1. 用 RT-Thread Studio 新建星火一号的工程（或者用 RT-Thread 仓库里星火一号的 BSP + env 工具）。
2. 在 RT-Thread Settings / menuconfig 里打开：
   - 和 ESP32 相连的那一路 UART：选引到排针的空闲 USART，避开调试串口和板载 Wi-Fi 模块用的那路，以原理图为准；
   - sensor 框架和板载温湿度、光照接近、六轴传感器的驱动。
3. 把 `applications/` 下的文件复制进工程的 `applications/`，替换掉原来的 `main.c`。
4. 改 `app_config.h`：
   - `SPARK_UART_NAME` 改成第 2 步打开的串口设备名；
   - 传感器设备名改成 BSP 实际注册的名字，烧进去后在 msh 里运行 `list_device` 就能看到。

## 文件

| 文件 | 内容 |
| --- | --- |
| `main.c` | 启动三个线程 |
| `comm.c` | 串口收发、CRC 校验、每秒发心跳和传感器上报、回应答 |
| `sensor.c` | 每秒读一次传感器；接近值持续超过阈值时报“有人靠近” |
| `ir.c` | 收到红外码上报；按 ESP32 的命令发射 |
| `board_port.c` | 和硬件相关的部分：传感器走 RT-Thread sensor 框架（v1 接口）；红外的三个函数还是空的 |
| `app_config.h` | 串口名、传感器设备名、阈值 |
| `spark_proto.h` | `shared/spark_proto.h` 的拷贝，改动时三处一起改 |

## 还要做

- 按原理图接上红外收发，实现 `board_port.c` 里的 `port_ir_init`、`port_ir_receive`、`port_ir_send`。可以先找 RT-Thread 软件包里的红外框架。
- 如果用的 RT-Thread 版本是 sensor v2 框架，`port_sensor_read` 里的数据结构和单位要按 v2 改。
- `APPROACH_THRESHOLD` 按实测的接近值调。

## 不接星火先测 ESP32 这边

用 USB 转串口模块接 ESP32 的 GPIO12/13，运行 `python spark/tools/fake_spark.py --port /dev/ttyUSB0` 假装星火：每秒发传感器数据，按回车模拟“有人靠近”。

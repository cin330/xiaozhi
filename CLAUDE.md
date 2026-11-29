# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 这个仓库是什么

AI 四足桌面机器狗项目（基于开源的小智 xiaozhi-esp32）。包括设计文档、`3d/` 里的 Blender 参数化外壳，以及三部分程序：`firmware/`（ESP32 固件）、`robot-server/`（电脑端服务）、`spark/`（星火一号），见下面“代码”一节。用户用中文交流，文档和代码注释都是中文。

**唯一权威文档是 `AI 桌面机器人 · 最终方案.md`**。V1 分电板文件和继电器版供电方案已经作废，以这份文档为准。改设计时直接改这份文档，并保持各节一致：引脚在第三节，供电在第四节，软件模块和 MCP 工具在第五节，协议在第六节，开发顺序在第八节，常见坑在第九节。

`系统设计框架.md` 是按最终方案整理的工程框架（仓库组织、固件和服务端的模块与接口、借鉴小智的构建烧录流程），和方案冲突时以方案为准；它第九节列的“建议”点确认后要回写方案。

**用户已确认的设计决定**：
- 资料冲突时以实物照片为准：外形是 `1.png`、`2.png` 里的四足机器狗，屏幕是 `lcd屏幕.jpg` 里的 1.3 寸 128×64 I2C OLED。
- 一共 6 个舵机：头部 2 个（左右、上下），4 条腿各 1 个。
- 头顶装 TTP223 触摸模块（OUT → GPIO1），机身装 MPU6050 IMU（和 OLED 共用 I2C，地址 0x68），用来做摸头、被拿起、摔倒这些身体感觉。两个都是可选件，没接固件照常运行。
- 电池供电：2 节 18650 串联（2S）装在开口朝下的电池盒里，机身底板开卡扣仓门换电池；不装充电模块，电池拿出来充。链路是 电池盒 → 2S 均衡保护板 → KCD1-106 船型开关 → 6V UBEC（舵机）/ 5V 降压（ESP32）。星火一号放在外接底座里，用自己的 USB 供电。

## 整体架构（要跨几节才能看全）

```
电脑 Python 服务端（大脑：VAD/ASR/Agent/RAG/LLM/TTS/记忆）
   ⇅ 小智 WebSocket 协议（JSON + Opus 音频；动作走 MCP JSON-RPC）
ESP32-S3 N16R8，基于 bread-compact-wifi 板型改的小智固件（薄客户端：唤醒、录放音、OLED 眼睛、6 路舵机、头顶触摸和机身 IMU 的反射层）
   ⇅ UART1 自定义帧（GPIO12 TX / GPIO13 RX，115200 8N1）
星火一号 STM32F407 + RT-Thread（可选：传感器、红外；放在狗身外面）
```

改动时要守住的不变量：

- **ESP32 是薄客户端**：换模型、改提示词、加知识库只改电脑端，不重新烧固件。API Key 只放电脑端环境变量。
- **动作和传感器全部走 MCP 工具**：固件用小智的 `AddTool` 注册 `self.robot.turn_head / play_action / walk / get_sensors / ir_send`，用 `AddUserOnlyTool` 注册大模型看不到的 `move_servo / set_trim / get_trims / calibrate_imu`（调试、校准用）；服务端不认识具体动作，加动作只改固件。服务端的“设备工具桥”把 `tools/list` 的结果转成 OpenAI 格式的 function calling。DeepSeek（`deepseek-flash`）和 Ollama 本地 Qwen 共用同一个 `openai` 客户端，只靠配置切换；DeepSeek 约 5 秒没出首字就降级到本地。换模型时两层协议都不变。本地小模型的工具控制在 10 个以内。
- **三层行为**：反射层在固件里（身体事件 50ms 内本地反应：眼睛 + 小动作，不等网络），认知层在电脑端（说什么、做什么、记忆）。大模型不管眨眼、摸头反应这类细节，只下发情绪和动作意图。身体事件名在固件 `robot_events.h` 和电脑端 `agent/events.py` 里各有一份，改名要两边一起改。
- **星火是可选的**：不接星火，语音和动作照样能跑。固件 3 秒收不到心跳就把星火标为离线，`get_sensors` 返回“不可用”，不能因此卡住。
- **舵机直接挂 ESP32**：GPIO8–11 分别对应左前、右前、左后、右后腿，经分电板 V2 的 J2–J5 接出；GPIO14 对应头部左右，GPIO17 对应头部上下。分电板 V2 只有 4 路插座，所以两个头部舵机临时串 220Ω 电阻，从 C1 焊脚取电。舵机电源来自 6V UBEC（调试时可用 5V 适配器），不能和 ESP32 的 5V 相连，所有 GND 必须共地；用 USB 烧录 ESP32 前要关总开关。
- 串口帧格式：`AA 55 | LEN | CMD | DATA | CRC8`，CMD 定义见第六节表格。

## 3D 模型（`3d/`）

Blender 5.0 参数化模型，所有尺寸以毫米为单位（场景 unit scale 0.001，1 BU = 1 mm）。

常用命令（PowerShell）：
- 后台整机构建 + 全局检查（不碰用户开着的 Blender）：写一个脚本，先删掉默认物体，`sys.path.insert(0, r"C:\Users\mytu\Desktop\xiaozhi\3d")`，再 `import build_robot as B; B.build_all(); import check; check.check()`，然后运行 `& "E:\blender\blender.exe" -b --factory-startup --python <脚本>`。整机构建约 5 秒，检查约 20 秒，报告写到 `3d/check_report.txt`。
- 在用户的 Blender 里（MCP 工具 `mcp__blender__*`，端口 9876，用户要先在 Blender 侧栏点连接）：用同样的 import 方式，先 `importlib.reload` 再调用。
- 导出网页查看器：`import export_glb; export_glb.export()` 写出 `3d/viewer/robot.glb`、`robot_meta.json`、`robot_glb.json`。后台模式直接运行 `export_glb.py`，会先 build 再导出。
- 出预览图：`render_preview.render(out_dir=...)`。
- 查看器已经发布为 artifact：https://claude.ai/artifact/6hDtmCCcfarJ2YLChA627d 。要更新，就重新导出后用同一个 `3d/viewer/index.html` 路径发布，同时附带 `robot_glb.json` 和 `robot_meta.json`。artifact 不托管 .glb，所以网页读的是 base64 副本 `robot_glb.json`。

结构和约定：
- `params.py` 是各模块共用的尺寸合同：坐标约定、舵机摆放 SERVOS、元器件包络 LAYOUT。零件模块只读它。各模块自己的常数写在模块顶部。
- `parts/` 下每个模块都提供 `build()`，只在自己的集合里建和删物体，可以重复运行：body（PART_机身）、head（PART_头部）、legs（PART_腿）、dock（PART_底座）、electronics（ELEC_元器件）。`build_robot.build_all()` 按 body → head → legs → dock → electronics 的顺序构建。机身自检会用到场景里已有的 ELEC 物体，所以改了元器件布局后，以 build_all 之后再跑的 `check.check()` 为准。
- 命名：打印件以 `PRINT_` 开头，元器件占位以 `ELEC_` 开头，临时物体以 `_TMP` 开头。关节是空物体 `HIP_左前/右前/左后/右后`（绕 X 转，正值脚往后）、`NECK_PAN`（绕 Z 转，正值头转向 +X）、`HEAD_TILT`（绕 X 转，正值低头）。查看器和 check.py 都靠这些名字工作。
- **坐标：机器狗朝 -Y，Z 朝上，+X 是它的左侧**。左腿 S1/S3 在 +X，ESP32 的 USB 口开在 -X 侧壁（机器狗右侧）。
- check.py 用精确布尔求交体积判断干涉（> 0.5 mm³ 才算）。零件模块可以在顶层定义 `CHECK_WHITELIST` / `CHECK_SWEEP_WHITELIST`，它会自动合并。
- Blender 5.0 的几个坑：
  - 凹多边形拉伸体做布尔运算对象时，精确求解器会静默返回空网格，要拆成凸块。
  - `mesh.materials.clear()` 会把所有面的 material_index 清零。
  - 后台模式下 engine 枚举只报 EEVEE，要用 try/except 直接赋值 `'BLENDER_WORKBENCH'`。

## 代码

开发机现在是 Fedora Linux（3D 一节的 PowerShell 命令是之前在 Windows 上用的）。

**`firmware/`**：git submodule，上游 `78/xiaozhi-esp32`，本地分支 `robot-dog`（还没 fork 到 GitHub，远程仍是上游，改动也还没提交）。
- 自己的代码只在 `main/boards/robot-dog/`；构建链上只改了 `main/Kconfig.projbuild`（加 `BOARD_TYPE_ROBOT_DOG`，并加进 `DISPLAY_OLED_TYPE` 的 depends）和 `main/CMakeLists.txt`。不要改小智核心代码，也不要改别的板型。
- 编译：`cd firmware && . ~/esp/esp-idf/export.sh && python scripts/build.py robot-dog --name robot-dog-sh1106 --language zh-CN`（ESP-IDF release/v6.1 装在 `~/esp/esp-idf`）。换变体会全量重编，约 5 分钟。不加 `--language` 默认是英文界面和英文唤醒词。屏幕是 SSD1306 就用 `robot-dog-ssd1306`。
- 产物：`build/merged-binary.bin` 从 0x0 整片烧录；`build/xiaozhi.bin` 是无线升级用的应用镜像。烧录前先关机身总开关：`idf.py -p /dev/ttyACM0 flash monitor`。
- 小智的接口和老文档不一样的地方：MCP 工具回调返回 `ToolResult`（`std::expected<ReturnValue, std::string>`，出错用 `std::unexpected`，服务端收到的是 JSON-RPC error）；返回 `cJSON*` 时所有权交给 MCP 服务端；LVGL 是 9.5。
- `spark_proto.h` 是 `shared/spark_proto.h` 的拷贝，改动时一起改。

**`robot-server/`**：电脑端 Python 服务，目录和接口见 `系统设计框架.md` 第四节。
- 虚拟环境 `robot-server/.venv`（Python 3.14），只装了轻量依赖；SenseVoice 要 `pip install -e '.[asr]'`（会装 torch），RAG 要 `.[rag]`。
- 测试：`cd robot-server && .venv/bin/python -m pytest -q`，用桩代替 ASR、TTS、LLM，覆盖 OTA、整轮对话（含工具调用和主动打招呼）、工具桥、降级、分句。
- 运行：`.venv/bin/python main.py`，OTA 和 WebSocket 都在 8000 端口。`tools/fake_device.py` 不接硬件模拟设备；`tools/mcp_call.py` 手动调设备工具（设备只在对话期间连着服务端）。
- 关闭两个模型思考模式的参数在 `config.yaml` 的 `extra_body` 里，还没按官方文档填。

**`shared/spark_proto.h`**：星火和 ESP32 共用的串口帧定义。测试：`gcc -std=c11 -Wall -Wextra -o /tmp/t shared/test_spark_proto.c && /tmp/t`。

**`spark/applications/`**：星火一号 RT-Thread 程序，sensor、ir、comm 三个线程。没编译过（本机没有 ARM 工具链）。和硬件相关的都在 `board_port.c`：传感器设备名要对照 BSP 改，红外收发函数还是空的。

## 文件处理注意

| 文件 | 说明 |
| --- | --- |
| `servo_power_board_v2_gerber.zip` | 分电板 V2 的 Gerber，原样上传嘉立创，不要解压或重新打包 |
| `机器狗_stls.zip` | 只当造型参考，装不下这些元器件，头部也不能转 |
| `星火1号用户手册_V1.1.0.pdf`（230 页，约 15MB）、`星火1号开发板原理图_V1_0.pdf` | 按页码范围读，不要整本读。这台机器没装 poppler，Read 渲染不了 PDF 页面，要用 Python `pymupdf` 提取文字或渲染图片；用 `python -I` 跑时要在脚本里 `sys.stdout.reconfigure(encoding="utf-8")`，否则 GBK 控制台会报错。查星火的串口引脚以原理图为准 |
| `1.png`、`2.png` | 目标外观：四足机器狗，头部屏幕显示两只眼睛 |
| `esp321–327.jpg` | ESP32-S3 N16R8 开发板的商品图，`esp327.jpg` 有引脚丝印和尺寸（57.15×27.94mm） |
| `lcd屏幕.jpg` | 1.3 寸 128×64 OLED 的尺寸图（模块 35.4×33.5mm，4 针；有效显示区上边离板上边 7.35） |
| `电池仓.jpg`、`保护板.jpg`、`降压.jpg`、`开关.jpg` | 用户买的电源件规格：3 节电池盒（2 节版的尺寸按它推算）、2S 20A 均衡保护板 48.4×20、UBEC（图里没有尺寸）、KCD1-106 开关尺寸图 |

## 还没解决的问题

- **要用实物复核的估计尺寸**：2 节电池盒（75.8×41.1×19.6，电芯离仓口边只剩 0.4mm）、UBEC（36×18×8）、5V 降压、喇叭厚度（15）、保护板厚度、舵盘尺寸和孔位。拿到实物后改 params.py 或对应模块顶部的常数，再跑 build_all + check。
- **分电板要改版**：V2 只有 4 路舵机插座，F1 保险丝的保持电流只有 2A；后面两个 M3 孔在电池盒正上方，用不上，改版时挪到喇叭上方。
- **3D 模型还没给头顶触摸和机身 IMU 留位置**：改法、位置推导和验收标准都在 `3d/改动方案-头顶触摸和机身IMU.md`（触摸模块贴头壳顶面减薄凹槽，中心 x 9.5、y -42.4；IMU 贴上盖内侧、ESP32 中段正上方）。这台 Linux 机器没装 Blender，要在装了 Blender 的电脑上按文档改，再跑 build_all + check。
- **IMU 和触摸的阈值要实测**：`config.h` 里的 `IMU_*`、`HEAD_PAT_MS` 都是估的。
- **配套文件缺失**：第十节列出的 `schematic_v2.pdf`、`preview_top_v2.png`、`preview_bottom_v2.png`、`README_v2.md` 不在这个目录里。
- 方案文档里的两处 `embedded content` 是从在线文档导出时留下的图表占位符，原图（架构图和时序图）可能还是旧的彩屏版本。

# AI 桌面机器人 · 最终方案

Nov 29, 2026 · @my

## 一、方案总览

做成一只四足桌面机器狗：造型参考 1.png、2.png 和 机器狗\_stls.zip，头部 OLED 显示眼睛。一共 4 个舵机，4 条腿各 1 个；头部固定在机身上，不能转动（早期方案头部还有左右、上下 2 个舵机，已经去掉）。

电脑是大脑，ESP32-S3 是耳朵、嘴巴、脸和四条腿，星火一号是可选的感官。ESP32 通过 Wi-Fi 连电脑，星火通过 Wi-Fi 和 MQTT 与 ESP32 通信（不用接线）；4 个舵机由 ESP32 直接控制，由分电板单独供电。

| 部分 | 角色 | 负责 | 不负责 |
| --- | --- | --- | --- |
| 电脑服务端 | 大脑 | 语音识别、Agent 决策、RAG 知识库、调用大模型（DeepSeek 或本地 Qwen）、语音合成、记忆 | 不直接接任何硬件 |
| ESP32-S3（小智固件改造） | 前端 | 唤醒词、录音上传、播放回复、OLED 眼睛表情、4 路腿部舵机（站立、坐下、走路、点头、摇屁股等动作）、头顶触摸和机身姿态（摸头、被拿起、摔倒时在本地立刻反应）、把动作和传感器注册成 MCP 工具 | 不跑大模型和知识库 |
| 星火一号（RT-Thread，可选） | 感官 | 温湿度、光照和接近、姿态、红外收发，经局域网 MQTT 定时上报给 ESP32 | 只连局域网的 MQTT broker，不连电脑服务端，不控制舵机 |
| 舵机分电板 V2 | 舵机电源 | 把 6V UBEC 的电源分给舵机（调试时可用 5V 适配器），转接 ESP32 的 4 路舵机信号 | 不给 ESP32 和星火供电 |

三条设计原则：

- **ESP32 只做薄客户端**：换模型、改提示词、加知识只改电脑端，不用重新烧固件。
- **舵机直接挂在 ESP32 上**：少一级转发，动作和语音容易同步；不接星火，机器人照样能说话和动作。
- **舵机单独供电**：舵机启动电流大，和主控分开供电，避免 ESP32 掉电重启。

&#91;embedded content: 系统架构 · 电脑、ESP32-S3、外设三层\]

从上往下是大脑、前端和外设三层：语音经 WebSocket 上传电脑，电脑的回答、表情和工具调用再发回 ESP32；舵机信号来自 ESP32，电源来自电池经 6V UBEC 单独降压的一路。

## 二、硬件清单

你已有 ESP32-S3、4 个舵机、星火一号、显示屏和喇叭；还要买 2 个舵机、麦克风、功放、电池供电的几样模块和分电板元件。拿到已有的东西先对一下“确认要点”一列。

### 主要模块

| 物品 | 推荐型号 / 规格 | 数量 | 状态 | 确认要点 |
| --- | --- | --- | --- | --- |
| ESP32-S3 开发板 | ESP32-S3-DevKitC-1 N16R8（16MB Flash、8MB PSRAM） | 1 | 已有 | 必须带 PSRAM，否则小智固件跑不起来 |
| 显示屏 | 1.3 寸 OLED，128×64 单色，4 针 I2C（GND、VCC、SCL、SDA） | 1 | 已有 | 1.3 寸的多为 SH1106 驱动，0.96 寸的多为 SSD1306，问卖家确认，固件里要选对（手上这块实测是 SSD1306）；GND 和 VCC 的顺序有两种版本，按丝印接 |
| 喇叭 | 4Ω 或 8Ω，2～3W 腔体喇叭 | 1 | 已有 | 接功放输出，不能直接接 ESP32 |
| 舵机 | MG90S 金属齿（SG90 也行） | 6 | 已有 4 个，再买 2 个 | 5V 供电的 180° 舵机；腿要撑起整个身体，优先用金属齿 |
| 星火一号 | RT-Thread 星火一号（STM32F407） | 1 | 已有，可选 | 不接也能跑通语音和动作 |
| 麦克风 | INMP441 I2S 数字麦克风模块 | 1 | 需购买 | 不要买模拟输出的驻极体模块 |
| 功放 | MAX98357A I2S 数字功放模块 | 1 | 需购买 | 直接接收 I2S 数字音频，不用另配 DAC |
| 头顶触摸 | TTP223 电容触摸模块（单键） | 1 | 需购买 | 保持出厂设置：点动、触摸时输出高电平，A、B 焊盘都不要短接；感应面朝外贴在头壳顶部内侧，隔着 2mm 以内的塑料也能感应 |
| 机身 IMU | MPU6050 六轴模块（GY-521） | 1 | 需购买 | 用螺丝或热熔胶牢牢固定在机身底板上，不能晃；AD0 接地，I2C 地址 0x68 |

### 供电

整机用两节 18650 串联（2S，7.4V）供电，电池仓开在机身底部，打开仓门换电池，电池拿出来在外面充。

| 物品 | 规格 | 数量 | 状态 | 用途 |
| --- | --- | --- | --- | --- |
| 18650 锂电池 | 平头或尖头按电池盒选 | 2 | 需购买 | 两节串联 |
| 2 节 18650 电池盒 | 约 75.8×41.1×19.6mm（按同系列 3 节盒推算，买到实物复核） | 1 | 需购买 | 开口朝下装在机身底部 |
| 2S 保护板 | 2S 20A 均衡版，48.4×20mm | 1 | 需购买 | 过充、过放、短路保护；要接电池中点线 |
| 船型开关 | KCD1-106，面板开孔 19.2×13mm | 1 | 需购买 | 总电源开关，装在后壁 |
| 6V UBEC | 输入覆盖 6～8.4V，输出 6V，建议 5A | 1 | 需购买 | 给 4 个舵机，经分电板 J1 |
| 5V 降压模块 | 输出 5V，1A 以上（UBEC 或 Mini-560 类） | 1 | 需购买 | 给 ESP32 的 5V 脚 |
| 18650 充电器 | 两槽 | 1 | 需购买或已有 | 电池拿出来充 |
| USB 数据线 | 按两块板的接口选 | 2 | 已有 | 烧录、调试；星火用它单独供电 |
| 5V 4A 适配器 + DC 母头线 | 5.5×2.1mm | 1 | 可选 | 只在开发调试时代替 UBEC 给舵机供电 |

### 舵机分电板 V2（嘉立创打样，元件全部直插）

| 位号 | 元件 | 数量 |
| --- | --- | --- |
| PCB | 60×42mm 双层板，上传 servo\_power\_board\_v2\_gerber.zip | 打样 5 片 |
| J1 | KF301-2P 螺丝端子，脚距 5.0mm | 1 |
| F1 | 直插自恢复保险丝，保持电流 2A（如 RXEF200） | 1 |
| D1 | SB560 肖特基二极管，DO-201AD（不要买成贴片的 SS56） | 1 |
| C1、C2 | 1000µF/16V 直插电解电容，直径 10mm，脚距 5mm | 2 |
| C3～C6 | 104 独石电容，脚距 2.54mm | 4 |
| R1 | 1kΩ 1/4W 色环电阻 | 1 |
| R2～R5 | 220Ω 1/4W 色环电阻 | 4 |
| LED1 | 3mm 绿色直插 LED | 1 |
| J2～J6 | 2.54mm 单排直针排针，截成 4 段 3 针 + 1 段 5 针 | 1 排 |
| 安装 | M3 铜柱和螺丝 | 4 套 |

### 线材、结构和工具

- 杜邦线母对母一排（约 40 根），连 ESP32、模块、分电板和星火。
- 面包板一块（可选），前期单独调试模块时用。
- 外壳：按实际元器件尺寸重新设计后 3D 打印。机器狗\_stls.zip（上盖、底盖、PCB 盖板、4 条腿）只当造型参考，它装不下这些元器件，头部也没有转动结构，见第九节。
- 工具：电烙铁、焊锡、万用表、斜口钳、热熔胶枪。
- 一台电脑（Windows、macOS 或 Linux），和 ESP32 连同一个 Wi-Fi；一个 DeepSeek API Key。想用本地 Qwen 的话，电脑最好有 8GB 以上显存的 NVIDIA 显卡，或 16GB 内存的 Apple 芯片 Mac。

## 三、接线与引脚分配

ESP32-S3 一共用 15 个 GPIO（机身 IMU 和 OLED 共用 I2C，不另占引脚）；麦克风、功放和 OLED 沿用小智“面包板 OLED 版”（板型 `bread-compact-wifi`）的默认引脚，固件改动最少。

| 外设 | 模块引脚 → ESP32-S3 | 供电 |
| --- | --- | --- |
| INMP441 麦克风 | WS → GPIO4，SCK → GPIO5，SD → GPIO6，L/R → GND | VDD 接 3V3 |
| MAX98357A 功放 | DIN → GPIO7，BCLK → GPIO15，LRC → GPIO16；喇叭接功放的 + 和 − | VIN 接 5V |
| OLED 屏幕 | SDA → GPIO41，SCL → GPIO42 | VCC 接 3V3，GND 接 GND |
| 分电板 J6 | 1 → GPIO8，2 → GPIO9，3 → GPIO10，4 → GPIO11，G → GND | 舵机电源走分电板 J1 |
| 头顶触摸 TTP223 | OUT → GPIO1 | VCC 接 3V3，GND 接 GND；三根线和 OLED 的线一起从头部走进机身 |
| 机身 IMU MPU6050 | SDA → GPIO41，SCL → GPIO42（和 OLED 共用 I2C 总线） | VCC 接 3V3，GND 接 GND，AD0 接 GND，INT 不接 |

### 舵机和插座对应

| 插座 | ESP32 引脚 | 舵机 | 用途 |
| --- | --- | --- | --- |
| J2 | GPIO8 | 舵机 1 | 左前腿 |
| J3 | GPIO9 | 舵机 2 | 右前腿 |
| J4 | GPIO10 | 舵机 3 | 左后腿 |
| J5 | GPIO11 | 舵机 4 | 右后腿 |

舵机线：橙色接 S（信号），红色接 +，棕色接 −。

### 引脚注意

- 不要用：GPIO0、3、46（启动配置脚），19、20（USB），26～37（Flash 和 PSRAM 占用），43、44（下载和日志串口）。
- OLED 的 VCC 接 3V3，不要接 5V：有些模块的 I2C 上拉电阻接在 VCC 上，接 5V 会把 5V 加到 ESP32 的引脚上。
- GPIO1 接头顶触摸模块；GPIO2、GPIO12、GPIO13、GPIO14、GPIO17 留作备用（GPIO12、13 原来接星火串口，14、17 原来接头部舵机）。
- OLED 和 IMU 两个模块都自带 I2C 上拉电阻，不用再加；I2C 线尽量短。
- GPIO18 别占：小智这个板型默认拿它做 MCP 测试灯，避开它可以少改默认配置。
- 小智 OLED 板型默认把 GPIO47 当触摸键、GPIO40 和 GPIO39 当音量键，要加按键就照这几个接；GPIO48 接的是开发板上的 RGB 灯，小智拿它做状态灯。
- 星火一号和 ESP32 之间不接线，都连同一个局域网 MQTT broker（第六节）。

## 四、供电方案

两节 18650 串联，经保护板和总开关后分成两路：6V UBEC 给舵机，5V 降压给 ESP32。星火一号放在机身外的底座里，用自己的 USB 供电。所有 GND 连在一起。

```text
电池盒（2S，7.4V，满电 8.4V）→ 2S 保护板 → 船型开关 ─┬→ 6V UBEC → 分电板 J1 → 4 个舵机
                                                     └→ 5V 降压 → ESP32 5V 脚 → 麦克风、功放、屏幕
星火一号 ← 自己的 USB 线
```

| 电源 | 供给 | 接法 | 电流（估算） |
| --- | --- | --- | --- |
| 6V UBEC | 4 个舵机 | UBEC 输出 → 分电板 J1 | 单个舵机转动时几百毫安，卡住时可到 1A 左右；走路时 4 条腿同时带负载 |
| 5V 降压 | ESP32-S3、麦克风、功放、屏幕、触摸模块、IMU | 降压输出 → ESP32 的 5V 和 GND 脚；模块从 ESP32 的 3V3 和 5V 取电 | 1A 以内，功放大音量时最大 |
| USB | 星火一号 | USB 线直插 | 几百毫安 |

### 电池和保护板

- 均衡保护板要接电池中点线。买到的电池盒已经引出一根中点细线，直接用（黑线→细线、细线→红线各约 4.2V 才对）；只有红黑两根线的盒子，要从盒里两节电芯之间的串联片焊一根出来。
- 买到的保护板丝印按电压标：0V 接电池负极、4.2V 接中点线、8.4V 接电池正极，输出是 ⊕ / ⊖ 两个大焊盘（别的板写 B− / BM / B+ 和 P+ / P−）。总开关串在 ⊕ 上；系统的 GND 只能从 ⊖ 取，从 0V 取会绕过保护板的 MOSFET，短路、过流、过放保护全部失效。
- 电池仓门在机身底部，一头两片舌片插进底板，另一头一个弹性卡钩。开仓：把机器狗翻过来，指甲伸进抠手位往外扳，再往后一抽。仓门建议用 PETG 打印，反复开关不容易断。
- 机身里没有充电模块，电池拿出来用 18650 充电器充。

### 共地

- J6 的 G 脚必须接 ESP32 的 GND，否则舵机信号没有参考地，会乱抖。
- UBEC 的 6V 不能和 ESP32 的 5V 连在一起。
- **用 USB 线给 ESP32 烧录时，先关掉总开关**：电脑 USB 的 5V 和降压模块的 5V 会并在 ESP32 的 5V 脚上，互相倒灌。

### 上电顺序

一个总开关同时给舵机和 ESP32 上电。ESP32 启动的约 1 秒里舵机没有信号，可能突然转一下，所以固件要在启动最早的阶段就输出站立姿态的 PWM。开发调试时如果用适配器给舵机单独供电，还是先上 ESP32、后上舵机，关机时先断舵机电源。

### 分电板 V2 的电路

6V UBEC（调试时可以换成 5V 适配器）→ F1 自恢复保险丝 → D1 防反接二极管 → C1、C2 储能 → J2～J5 四个舵机插座。

- **F1**：2A 保持电流；接线短路时断开，冷却后自动恢复。4 条腿同时带负载走路时电流可能超过 2A，如果频繁断电，就换保持电流更大的保险丝，分电板改版时一起考虑。
- **D1**：电源接反时截止，保护全板；压降约 0.4V。UBEC 6V 供电时舵机实际拿到约 5.6V；用 5V 适配器调试时约 4.6V，力矩略小但能正常用。
- **C1、C2（1000µF）**：舵机同时启动时补充瞬间电流；\*\*C3～C6（104）\*\*就近滤掉高频噪声。
- **R2～R5（220Ω）**：串在信号线上，舵机插反时限制流进 ESP32 引脚的电流。
- **LED1**：舵机电源指示灯。
- **J1 的 − 焊盘**直接连在底层整块地铜上，没有做十字散热焊盘，焊接时热量被铜皮吸走，容易虚焊；焊这一脚要用大烙铁头多加热几秒。改版时加上十字散热焊盘。

## 五、软件架构

三部分靠协议解耦，可以分开开发：电脑端用 Python 写一个兼容小智协议的服务，ESP32 刷改过板级配置的小智固件，星火跑一个 RT-Thread 小程序。

### 电脑服务端（Python）

| 模块 | 做什么 | 推荐实现 |
| --- | --- | --- |
| 接入层 | OTA 接口告诉设备 WebSocket 地址；收发 JSON 消息和音频 | FastAPI + websockets |
| 音频 | Opus 解码成 PCM；TTS 结果编码回 Opus | opuslib |
| VAD | 判断用户什么时候说完 | Silero VAD |
| ASR | 语音转文字，同时给出语种、情绪、声音事件标签 | FunASR SenseVoice（本地运行，中文效果好） |
| 闸门 | 识别结果进对话前用规则挡掉噪声、外语和旁人的零碎话；更长的旁人对话由大模型回 `[silent]` 不接 | 自己写（`agent/gate.py`） |
| Agent | 组织对话、决定调用哪个工具、多轮对话 | 自己写，用 OpenAI 兼容格式的 function calling（两种大模型通用） |
| RAG | 资料切块、向量化，检索相关段落放进提示词 | bge-small-zh 或 bge-m3 + Chroma |
| LLM | 生成回答和情绪标签 | DeepSeek API 或 Ollama 本地 Qwen3.5，可切换（见下一小节） |
| TTS | 文字转语音，按句流式输出 | 先用 edge-tts，之后可换本地 CosyVoice |
| 设备工具桥 | 把 ESP32 上报的 MCP 工具转成 DeepSeek 可调用的函数 | 自己写；用 MCP 旧版流程（2024-11-05），工具名里的点转成下划线（OpenAI 函数名不允许有点） |
| 记忆 | 对话历史（带每句回答的情绪标签）、用户偏好 | SQLite |

### 大模型：DeepSeek API 和 Ollama 本地 Qwen 两个都接

两者都提供 OpenAI 兼容接口、都支持工具调用，Agent 代码写一份，改配置就能切换。建议默认用 DeepSeek，断网或超时自动切到本地 Qwen。

| 对比项 | DeepSeek API（deepseek-flash） | Ollama 本地 Qwen3.5 |
| --- | --- | --- |
| 回答质量 | 强，复杂问题和连续多次工具调用更稳 | 9B 日常聊天和简单指令够用，复杂推理弱一些 |
| 工具调用 | 官方支持 Tool Calls | Ollama 的 /v1 接口支持 tools；接入前先用你的 MCP 工具实测 |
| 费用（2026 年 11 月官网价） | 每百万 tokens：输入（未命中缓存）空闲 1 元、高峰 2 元；输出空闲 4 元、高峰 8 元 | 免费，只耗电 |
| 电脑要求 | 能上网即可 | qwen3.5:9b 约 6.6GB，建议 8GB 以上显存（RTX 4060 Laptop 8GB 实测：8K 上下文占 5.7GB，和 SenseVoice 一起 7.6GB）；低配用 qwen3.5:4b，约 3.4GB |
| 断网 | 不能用 | 能用 |
| 隐私 | 对话内容发到 DeepSeek 服务器 | 全部留在本机 |

DeepSeek 高峰时段是北京时间工作日 9:00–12:00 和 14:00–18:00，其余时间按空闲价。按每轮对话约 4000 个输入 token、200 个输出 token 估算，高峰时每轮约 1 分钱。

配置示例（两边用同一个 openai 客户端）：

```python
import os
from openai import OpenAI

LLM = {
    "deepseek": dict(base_url="https://api.deepseek.com",
                     api_key=os.environ["DEEPSEEK_API_KEY"],
                     model="deepseek-flash"),
    "local":    dict(base_url="http://localhost:11434/v1",
                     api_key="ollama",  # Ollama 不校验，随便填
                     model="shier"),   # qwen3.5:9b + 8K 上下文，见 robot-server/ollama/Modelfile
}

def make_client(name):
    cfg = LLM[name]
    return OpenAI(base_url=cfg["base_url"], api_key=cfg["api_key"]), cfg["model"]
```

使用要点：

- **语音对话关掉思考模式**：两个模型都有思考模式，开着首句回复会明显变慢。DeepSeek 传 `thinking: {type: disabled}`；qwen3.5:9b 默认会先思考上千字，实测经 Ollama 的 OpenAI 兼容接口只有 `reasoning_effort: none` 能关掉。
- **自动降级**：DeepSeek 请求报错或 2.5 秒没有返回第一个字（实测首字中位 0.38 秒、P95 0.66 秒），就按本地模型的档位（历史和示范给得少一些）重新拼提示词，用本地 Qwen 重试这一轮。连续失败 2 次就熔断，接下来 5 分钟直接用本地模型。本地模型平时不常驻显存，第一次降级要等十几秒加载。
- **断网时说不了话**：语音合成用的 edge-tts 是在线服务，断网时本地 Qwen 能想出回答也说不出来。本地备用现在只防 DeepSeek 自己慢、故障或欠费；要断网也能说话，还得加一个本地 TTS。
- **模型名**：DeepSeek 旧的 deepseek-chat 名称已弃用，现在用 deepseek-flash。
- **给本地模型的工具别太多**：小模型面对的工具越多越容易选错，控制在 10 个以内，描述写清楚。

目录结构（各模块的接口见 `系统设计框架.md` 第四节）：

```text
robot-server/
├── main.py          # 启动 OTA（HTTP）和 WebSocket，同一个端口 8000
├── config.yaml      # 端口、模型、VAD 参数；密钥只从环境变量读
├── protocol/        # 小智协议：OTA、会话（hello / listen / stt / llm / tts）、MCP 客户端
├── audio/           # Opus 编解码、VAD、下行音频按实时节奏发送
├── asr/             # 语音识别（可替换）
├── tts/             # 语音合成（可替换）
├── llm/             # DeepSeek / 本地 Qwen 路由和自动降级
├── agent/           # 对话循环、工具桥、提示词、情绪标签和分句
├── rag/             # 文档导入、向量库、检索
├── memory/          # SQLite 记忆
├── knowledge/       # 你的知识库原始文档
└── tools/           # fake_device.py 模拟设备；mcp_call.py 手动调设备工具（校准）
```

### ESP32-S3 固件（基于小智 xiaozhi-esp32）

- **新建板型** `main/boards/robot-dog/`：以 `bread-compact-wifi`（面包板 OLED 版）为模板，按第三节加上舵机、头顶触摸和 IMU 的引脚。官方 bread-compact-wifi 只有 SSD1306 的固件变体，所以板型的 `config.json` 自带 `robot-dog-sh1106` 和 `robot-dog-ssd1306` 两个变体，并把板型加进 Kconfig 里 OLED Type 选项的 depends 列表；按屏幕实际的驱动选变体，选错会花屏。编译命令 `python scripts/build.py robot-dog --name robot-dog-sh1106 --language zh-CN`，不加 `--language` 默认是英文界面和英文唤醒词。唤醒词用自定义的“你好十二”（MultiNet7 命令词）：build.py 不支持自定义唤醒词，编完再运行 `python main/boards/robot-dog/use_custom_wake_word.py && idf.py build`。
- **指向自己的服务器**：配网页面的“自定义 OTA 地址”填 `http://<电脑 IP>:8000/xiaozhi/ota/`，设备开机从这里拿到 WebSocket 地址；换电脑地址不用重新编译。
- **舵机驱动**：用 LEDC 输出 4 路 50Hz PWM。对外只用逻辑角：0 是站立，正方向和 3D 模型的关节约定一致（腿正值脚往后）；限位 ±35°。动作放进一个队列，每 20ms 走一小步做平滑插值；工具回调只把动作放进队列就返回“已开始执行”，大模型可以边说边动。点头、摇屁股这类小动作是“相对动作”，在当前姿势上叠加、做完回到原姿势，所以坐着、趴着也能做。腿是直腿、只能前后摆，每一角最多降 11mm，所以两条前腿不能同时离地，抬一条腿前先让身子后仰；走路靠四条腿一起“慢推快收”往前蹭（见系统设计框架 3.4）。每个舵机存一个校准偏移量（NVS 命名空间 `robot_trims`，键 `s1`～`s4`），装好后把站立姿态调准。步态和动作参考了小智仓库里的 `otto-robot` 板型和乐鑫 ESP-HI 机器狗板型。
- **注册 MCP 工具**（用小智的 AddTool 接口）：
  - `self.robot.play_action(name)`：预设动作，工具说明里给每个动作写了做法和适合的情绪，让大模型按情绪挑：stand 站好（同时是急停，清空排队的动作、回到站立）、sit 坐下、lie\_down 趴下、nod 点头（同意）、shake\_head 扭身子摇头（否定）、look\_around 扭身子张望（好奇）、wave 身子后仰抬左前腿招手（打招呼）、wag 摇屁股（开心）、bounce 蹦跶（兴奋）、bow 前趴邀玩（想玩）、paw 刨地（着急）、beg 左右前腿轮流抬起来作揖（撒娇）、push\_up 俯卧撑（炫耀）、stretch 伸懒腰（放松）、sway 左右歪（得意）、rock 前后摇（无聊）、shiver 发抖（冷、害怕）、doze 趴下打盹（困了）。nod、shake\_head、look\_around、wag、shiver 是相对动作；sit、lie\_down、doze 做完保持那个姿势，其余做完回到站立
  - `self.robot.walk(direction, steps, speed)`：走路，direction 取 forward、backward、turn\_left、turn\_right，steps 1～10
  - `self.robot.get_sensors()`：返回身体状态（站在桌上、被拿在手里还是摔倒了）和星火最近一次上报的环境数据
  - `self.robot.ir_send(code)`：让星火发一个红外码，code 是 `NEC:00FF30CF` 这样的字符串（小智工具的整数参数装不下 32 位无符号数）
  - 只给用户、大模型看不到（用 AddUserOnlyTool 注册）：`self.robot.move_servo(id, angle, speed)` 单独转一个舵机（id 1～4），`self.robot.set_trim(id, trim)` 保存校准偏移（−30～30），`self.robot.get_trims()` 读校准值，`self.robot.calibrate_imu()` 把当前姿态存成“立正”。调试和校准时用服务端的 `tools/mcp_call.py` 调。
  - 大模型能看到的是小智自带的 3 个通用工具（设备状态、音量、屏幕主题）加上面 4 个，共 7 个，满足本地小模型 10 个以内的要求。
- **表情**：服务端在 llm 消息里带 emotion，固件按情绪切换 OLED 上的眼睛。屏幕是 128×64 单色，照 1.png 画两只眼睛，由圆角块、粗线和熄灭的遮罩拼出：普通（带高光，随机眨眼，空闲时左右张望）、开心（^ ^ 轻轻跳）、爱心（loving，一跳一跳）、难过（外眼角下垂、掉眼泪）、生气（内眼角压低）、惊讶（圆眼）、思考（往右上看）、困惑（一大一小）、眨一只眼（winking）、睡觉（一条线、冒 z），反射层另外用眯眼 > < 和晕乎乎的 X；没列到的情绪按普通显示。聆听时睁大眼睛，连接时思考，空闲 5 分钟后睡觉，一碰就醒。平时全屏显示眼睛，对话文字不上屏；只有系统提示（配网、激活码、报错）和音量通知才切到文字页。
- **星火链路**：用小智自带的 MQTT 客户端连局域网 broker（地址和账号由电脑端 OTA 下发），缓存星火最新的传感器数据；星火报“有人靠近”时交给反射层处理。
- **身体感觉**：头顶 TTP223 用小智的 Button 类读，短按算“拍一下”（head\_tap），按住 0.8 秒或连摸 3 下算“摸头”（head\_pat）。机身 IMU 每 20ms 读一次，判断被拿起（picked\_up）、被放下（put\_down）、被摇晃（shaken）、摔倒（fallen）、重新站好（recovered）；自己在做动作时不判断“被拿起”，免得把走路当成被人拿起来。“立正”方向可以用 calibrate\_imu 校准，阈值在 `config.h` 里，要按实物调。IMU 和触摸都是可选件，没接也照常运行。
- **反射层**：身体事件先在本地立刻反应，不联网：头顶一按下眼睛就眯成 > <（不等判断是拍还是摸）；拍一下（单击或双击）先愣一下、身子前端一缩，再眨一只眼；摸头（按住 0.8 秒或连拍三下）摇屁股，松手冒爱心（正在做别的动作时这两种只动眼睛）；被拿起停下所有动作、睁大眼、四条腿划几下；摔倒停下、委屈的眼睛；被摇晃眼睛转成 X。然后再告诉电脑：正在对话时发 MCP 通知；空闲时只有有人靠近（冷却 5 分钟）、被拿起（2 分钟）、被摇晃（2 分钟）、摔倒（30 秒）、摸头（2 分钟）会借用唤醒词入口让电脑主动说一句。被拿在手里或摔倒时，walk 和 play\_action 会被拒绝并说明原因。

### 星火一号程序（RT-Thread）

- **sensor 线程**：每秒读一次温湿度（AHT21）、光照和接近（AP3216C）、六轴姿态（ICM20608）。照官方例程直接调 aht10、ap3216c、icm20608 软件包的接口，不走 sensor 框架。
- **ir 线程**：接收红外遥控码；按 ESP32 的命令发射红外码。用官方的 infrared 软件包，只支持标准 NEC（发射 PB1，接收 PF8）。
- **comm 线程**：板载 RW007 连 Wi-Fi，用 Paho MQTT 连 broker，每秒发一次传感器数据，收 ESP32 的红外命令；Wi-Fi 和 broker 断了都自己重连。
- **工程**：以官方 BSP（sdk-bsp-stm32f407-spark）的 05\_iot\_mqtt 例程为底（已带 RW007 和 Paho MQTT），加上传感器和红外软件包，由 `spark/tools/make_project.sh` 拼出来并编译。Wi-Fi 和 broker 的账号写在不进 git 的 `spark/applications/secrets.h`。
- **事件检测**：有人靠近时主动上报。星火放在狗身外面，六轴测的是星火自己的姿态；被拿起、摔倒由机身 IMU 在 ESP32 上判断，星火不做。
- **板载屏幕（可选）**：显示连接状态和传感器读数。

## 六、通信协议

ESP32 和电脑之间用小智的 WebSocket 协议，自己的服务端照它实现即可；ESP32 和星火之间经局域网 MQTT broker 收发几条 JSON 消息。大模型只和电脑通信，换 DeepSeek 还是本地 Qwen，这两层协议都不变。

### ESP32 ↔ 电脑（小智协议）

| 方向 | 消息 | 作用 |
| --- | --- | --- |
| 设备 → 电脑 | HTTP OTA 请求 | 开机先问服务器，拿到 WebSocket 地址和 token |
| 设备 → 电脑 | hello | 握手：音频格式（Opus、16kHz、单声道、60ms 一帧）、是否支持 MCP |
| 电脑 → 设备 | hello | 回 session\_id 和下行音频参数 |
| 设备 → 电脑 | listen：detect / start / stop | detect 表示唤醒词触发，文字以 `robot_event:` 开头时是空闲时的身体事件（如 `robot_event:picked_up`）；start、stop 表示开始、结束录音；start 带 mode，robot-dog 固件打开了 `CONFIG_USE_SERVER_AEC`，用的是 realtime 模式 |
| 设备 → 电脑 | 二进制 Opus 帧 | 麦克风音频，边说边传；realtime 模式下设备说话时也照常上传，电脑靠它判断用户有没有开口打断 |
| 电脑 → 设备 | stt | 识别出的文字，屏幕显示 |
| 电脑 → 设备 | llm（emotion） | 情绪，如 happy、thinking，屏幕切换表情 |
| 电脑 → 设备 | tts：start / sentence\_start / stop + 二进制 Opus 帧 | 播放回复；sentence\_start 带当前这句话的文字 |
| 设备 → 电脑 | abort | 用户按键或说唤醒词打断，电脑停止发送语音 |
| 设备 → 电脑 | mcp 通知 notifications/robot\_event | 对话中的身体事件，params 里是事件名。被拿起、被摇晃、摔倒、重新站好这几种，电脑在没说话时会主动说一句；其它的放进下一轮的提示词 |
| 双向 | mcp（JSON-RPC 2.0） | 电脑用 tools/list 取工具列表，用 tools/call 让设备动作或读数据 |

**说话时被打断**：板子没有回声消除，麦克风会录到喇叭里它自己的声音。电脑在它说话期间继续对上传的声音做 VAD，连续听到 0.5 秒人声就先识别这一段；识别出的字大部分出现在它最近说的几句话里，就当成回声忽略，否则立即停止合成、发 tts stop，再把用户这句话听完当成新的一轮。参数在 `config.yaml` 的 `barge_in` 里。

自己的 OTA 响应只返回 websocket（地址、token 和星火的 MQTT broker）、server\_time、firmware 三项。**不能带 mqtt**：只要有 mqtt 对象（哪怕是空的），设备就改走 MQTT；**也不能带 activation**：带了设备会一直显示激活码、等待绑定。MCP 用旧版流程：hello 之后电脑先发 initialize（protocolVersion 2024-11-05），再发 tools/list（withUserTools 为 false，有 nextCursor 就继续翻页），之后才 tools/call；固件里工具回调返回的错误走 JSON-RPC 的 error 字段。

### ESP32 ↔ 星火一号（MQTT）

两边都连局域网里同一个 MQTT broker（用户自己的服务器，不是电脑上的 robot-server），QoS 0，消息都是 UTF-8 文本。主题和格式写在两边共用的头文件 `shared/spark_proto.h` 里（固件板型目录和星火工程各放一份拷贝，改动时三处一起改）。

| 主题 | 方向 | 内容 |
| --- | --- | --- |
| robotdog/spark/sensor | 星火 → ESP32 | 每秒一次，JSON：`{"temperature":23.5,"humidity":41.0,"light":320,"proximity":12,"pitch":-1.5,"roll":3.0}`，单位 ℃、%、lux、0～1023（越近越大）、°；俯仰和横滚是星火自己的姿态 |
| robotdog/spark/event | 星火 → ESP32 | 事件，JSON：`{"event":"approach"}` 有人靠近；`{"event":"ir_recv","code":"NEC:00FF30CF"}` 收到红外码 |
| robotdog/spark/status | 星火 → ESP32 | 保留消息：连上 broker 时发 `online`；`offline` 是遗嘱，星火掉线后 broker 替它发 |
| robotdog/spark/ir\_send | ESP32 → 星火 | 红外码文本，和 MCP 工具 ir\_send 的 code 一样，例如 `NEC:00FF30CF`；先只支持标准 NEC |

- **broker 地址**：ESP32 从电脑端 OTA 回复的 websocket 段里拿（`spark_broker`、`spark_user`、`spark_pass` 三个键，小智会把这一段原样存进 NVS），电脑端在 `config.yaml` 的 `spark` 里配、密码放环境变量 `SPARK_MQTT_PASSWORD`；星火的写在 `secrets.h`。改了地址，ESP32 重启后生效。
- **离线判断**：ESP32 超过 3 秒没收到星火的消息、或收到 `offline`，就把星火标为离线；此时 get\_sensors 返回“传感器暂不可用”，ir\_send 返回“星火一号没有连接”。broker 没配或连不上时也一样，语音和动作照常。
- **延迟**：局域网里几十毫秒，只影响星火的数据和事件；对话走 ESP32 和电脑之间的 WebSocket，不受影响。

## 七、一次对话的完整流程

以“点个头，房间多少度？”为例，一句话会在四方之间来回 13 次消息。

&#91;embedded content: 一次对话的时序 · 从唤醒到播报\]

大模型只和电脑打交道；点头这类动作由大模型发起工具调用，经 MCP 回到 ESP32 执行（高亮的箭头），所以换 DeepSeek 还是本地 Qwen 都不用改固件。

## 八、开发步骤

按下面顺序推进，每一步都能单独验收，出问题容易定位。分电板打样要等几天，可以和第 1、2 步同时进行。

1. **验证硬件接线**：ESP32 先刷官方小智固件（面包板 OLED 版，屏幕型号选 128×64），连官方服务器。验收：能唤醒、能对话、屏幕有表情，说明麦克风、功放、屏幕都接对了。
2. **自建服务端最小闭环**：电脑跑 OTA 和 WebSocket，串起 ASR → DeepSeek → TTS，固件 OTA 地址改成电脑。可以先用 `robot-server/tools/fake_device.py` 不接硬件跑通，再换真机。验收：用自己的服务器能聊天。
3. **舵机**：焊好分电板 V2，按 README 上电测试；烧上 robot-dog 板型固件。舵机先通电回 90°（逻辑角 0）再装舵盘和腿；用 `robot-server/tools/mcp_call.py` 调 move\_servo 逐个确认转动方向，再用 set\_trim 校准。验收：4 条腿能回到站立姿态，4 个舵机都能平滑来回转。
4. **MCP 动作工具和身体感觉**：固件注册 play\_action、walk 等工具，服务端把工具交给大模型。验收：说“点个头”，它点头；说“坐下”，它坐下；说“往前走两步”，它能走。再装上头顶触摸和机身 IMU，放平后调用 calibrate\_imu，按日志调 `config.h` 里的阈值。验收：摸头会眯眼摇屁股，拿起来会惊讶并划腿，放倒会委屈地求扶，被拿在手里时让它走路会说明走不了。
5. **Agent、RAG 和本地模型**：导入你的资料，加对话记忆；装 Ollama 和 Qwen3.5（`ollama create shier -f ollama/Modelfile`），接上自动降级。改了人设、示范或模型就跑 `tools/persona_eval.py` 对比。验收：回答能用上知识库；DeepSeek 不可用时（把地址改错来模拟）仍能对话和动作。断网也能说话要等加上本地 TTS。
6. **接入星火一号**：RT-Thread 采集传感器，经 MQTT 发给 ESP32；固件缓存并注册 get\_sensors。可以先用 `spark/tools/fake_spark.py` 假装星火测 ESP32 这边。验收：问“房间多少度”能答出来。
7. **整机**：打印外壳并装配（空间安排见第九节），整理走线，调步态和表情，连续运行几小时观察稳定性。

## 九、注意事项与常见坑

最常见的问题是共地和供电，其次是网络和模型配置。

- **舵机乱抖**：多半是 J6 的 GND 没接 ESP32 的 GND。
- **ESP32 反复重启**：检查舵机是不是从 ESP32 的 5V 取电了；舵机必须走分电板。
- **小智固件编译不过或跑不起来**：ESP-IDF 要 v6.0.1 及以上，小智 README 推荐 `release/v6.1` 分支（不是 v6.1 tag），5.x 已经不支持；开发板要带 PSRAM。
- **接上功放后开发板 5V 掉到 1V 左右**：开发板的 `5Vin` 脚出厂只能往里输入电，USB 的 5V 不送到这个脚上。用 USB 调试时要用焊锡短接 RGB 灯旁边的 `IN-OUT` 焊盘；短接后插 USB 前必须先关总开关，否则 5V 降压和电脑 USB 会互相灌电。
- **舵机电压约 4.6V**：这是防反接二极管的压降，正常。
- **舵机猛转撞结构**：固件里给每个舵机设角度上下限，动作做平滑。
- **原 STL 外壳装不下**：按 STL 量，底盖外形约 96×58×22mm，上盖约 84×57×13mm，合起来高不到 35mm。4 个舵机、ESP32 开发板（57×28mm）、功放、喇叭（约 70×30mm）、电池和分电板（60×42mm，1000µF 电容立着将近 2cm 高）都放不进去。所以外壳要按实际元器件尺寸重新设计，原 STL 只当造型参考。机身里的接线尽量直接焊，不用杜邦线。
- **星火一号装不进去**：整板 115×89mm，比机身还大，放在外接底座里，经 Wi-Fi 和 MQTT 通信，和狗之间没有线。
- **腿装歪了**：舵机先通电回 90° 再装，剩下的偏差用固件里每个舵机的校准偏移量修正。
- **屏幕错位或花屏**：menuconfig 里 OLED 型号选错了，SH1106 和 SSD1306、128×32 和 128×64 都要和实物对上；robot-dog 板型按屏幕选 `robot-dog-sh1106` 或 `robot-dog-ssd1306` 变体。
- **固件是英文界面、说“你好十二”不唤醒**：编译时没加 `--language zh-CN`，小智的构建脚本默认是 en-US 和英文唤醒词；或者 build.py 之后没运行 `use_custom_wake_word.py`，唤醒词还是“你好小智”。
- **“你好十二”叫不醒或者自己醒**：自定义唤醒词靠通用的命令词模型，没有专门训练过，阈值要实测调（`use_custom_wake_word.py --threshold`，默认 20，越小越灵敏）。
- **设备一直显示激活码，或者不连 WebSocket**：自己的 OTA 响应里带了 activation 或 mqtt，见第六节。
- **线会拖着走**：开发阶段 ESP32 的 USB 线和舵机电源线都从外面进来，走路先在桌面上短距离试；换成电池后就没有这个问题。
- **连不上电脑**：电脑和 ESP32 要在同一个 Wi-Fi；防火墙放行服务端口；路由器里给电脑固定 IP。
- **回复太慢**：确认大模型关了思考模式；TTS 按句流式输出，不要等整段生成完。
- **本地 Qwen 乱调工具**：简化工具描述、减少工具数量；不行就换更大的模型，或改回 DeepSeek。
- **本地 Qwen 不说话、等很久才回**：没关思考模式，它会先想上千字；经 Ollama 的 OpenAI 兼容接口要传 `reasoning_effort: none`，`think: false` 不管用。
- **旁边有人说话它也接**：服务端先用闸门挡掉噪声和零碎话，更长的旁人对话靠大模型回 `[silent]`。还是爱接话就收紧 `config.yaml` 的 `gate`（缩短注意力窗口、加大窗口外的字数）；该回的话不回就反过来放宽。日志里“闸门丢弃 / 闸门没接 / 不接话”就是被挡下的话。
- **机器人听到自己说话**：喇叭和麦克风尽量离远、朝向相反。
- **密钥安全**：DeepSeek API Key 只放电脑端环境变量，不写进固件，也不要传到 GitHub。
- **星火离线**：固件要处理 broker 没配、连不上或星火不在线的情况，不能因此卡住。
- **一碰就以为被拿起，或者走路时误报**：IMU 没固定牢，或者阈值太低。IMU 要牢牢固定在底板上，放平后先调用 calibrate\_imu，再看日志调 `config.h` 里的 `IMU_*` 阈值。
- **摸头没反应或一直触发**：TTP223 的 A、B 焊盘要保持出厂（点动、高电平有效）；感应面离头壳外表面 2mm 以内，旁边不要有金属；上电时手不要碰着，它上电那一刻会自动校准。

## 十、配套文件与参考

下单和焊接分电板用下面这些文件；之前的 V1 分电板文件和上一版方案文档（继电器版供电）已作废，以本文为准。

| 文件 | 用途 |
| --- | --- |
| servo\_power\_board\_v2\_gerber.zip | 上传嘉立创下单，不要解压 |
| schematic\_v2.pdf | 分电板原理图，对照焊接 |
| preview\_top\_v2.png、preview\_bottom\_v2.png | 和嘉立创在线预览对照 |
| README\_v2.md | 下单参数、元件清单、焊接和上电测试步骤 |

外壳按元器件尺寸重新设计，造型参考 机器狗\_stls.zip 和 1.png、2.png。

### 代码

| 位置 | 内容 |
| --- | --- |
| 操作说明书.md | 零件到齐后的动手步骤：接线、烧录、校准、装配、验收和故障排查 |
| 系统设计框架.md | 工程框架：仓库组织、各模块和接口、构建烧录流程 |
| firmware/ | fork 的小智固件（git submodule），自己的代码都在 `main/boards/robot-dog/` |
| robot-server/ | 电脑端 Python 服务 |
| spark/ | 星火一号 RT-Thread 程序（applications 目录） |
| shared/spark\_proto.h | 星火和 ESP32 共用的 MQTT 主题和消息格式 |
| 3d/ | Blender 参数化外壳 |

### 参考项目和来源

- [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32)：ESP32 端固件，通信协议文档也在这个仓库里。
- [xiaozhi-esp32 板型目录](https://github.com/78/xiaozhi-esp32/tree/main/main/boards)：`bread-compact-wifi` 是面包板 OLED 版；`otto-robot` 和 ESP-HI 机器狗（ESP32-C3）可以参考舵机和动作代码。
- [xiaozhi-esp32-server](https://github.com/xinnan-tech/xiaozhi-esp32-server)：开源的 Python 服务端，写自己的服务端时可以对照协议细节。
- [DeepSeek 模型与价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)：模型名、峰谷价格、Tool Calls 支持。
- [Ollama OpenAI 兼容接口](https://docs.ollama.com/api/openai-compatibility)：/v1/chat/completions 支持 tools。
- [Ollama 工具调用](https://docs.ollama.com/capabilities/tool-calling)：本地模型的 function calling 用法。

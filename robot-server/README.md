# robot-server

机器狗的电脑端服务：兼容小智协议的 OTA + WebSocket，语音识别 → Agent（工具调用、知识库、记忆）→ 大模型 → 语音合成。
模块和接口见上层仓库《系统设计框架》第四节，协议见《最终方案》第六节。

## 安装

```bash
sudo dnf install opus            # opuslib 需要系统的 libopus
cd robot-server
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'          # 基础依赖和测试工具
.venv/bin/pip install -e '.[asr]'          # SenseVoice 语音识别（会装 torch，较大）
.venv/bin/pip install -e '.[rag]'          # 知识库（可选，config.yaml 里 rag.enabled 打开）
```

FunASR 和 torch 对新 Python 版本的支持可能滞后；装不上的话用 conda 建一个 Python 3.11 的环境。

## 运行

```bash
export DEEPSEEK_API_KEY=sk-...        # 只放环境变量，不写进文件
.venv/bin/python main.py
```

- OTA 和 WebSocket 都在 8000 端口。设备配网页面的“自定义 OTA 地址”填 `http://<电脑 IP>:8000/xiaozhi/ota/`。
- 第一次运行会下载 Silero VAD 模型到 `data/`，SenseVoice 模型会下载到 modelscope 缓存。
- 防火墙放行端口：`sudo firewall-cmd --add-port=8000/tcp --permanent && sudo firewall-cmd --reload`。
- 本地模型：装 Ollama 后 `ollama pull qwen3.5:9b`，DeepSeek 约 5 秒没出首字就自动改用本地。
- 关闭思考模式的参数还没填：按 DeepSeek 和 Ollama 的官方文档写进 `config.yaml` 里对应的 `extra_body`。

## 不接硬件测试

```bash
.venv/bin/python -m pytest -q                              # 单元测试和整轮对话测试（用桩代替模型）
arecord -f S16_LE -r 16000 -c 1 -d 4 question.wav          # 录一句话
.venv/bin/python tools/fake_device.py --wav question.wav   # 模拟设备走完整流程，回复存成 reply.wav
.venv/bin/python tools/fake_device.py --event approach     # 模拟身体事件：approach、head_pat、picked_up、shaken、fallen
```

## 校准舵机

设备只在对话期间连着服务端：先按 BOOT 键或说唤醒词，再运行：

```bash
.venv/bin/python tools/mcp_call.py list
.venv/bin/python tools/mcp_call.py call self.robot.move_servo '{"id": 1, "angle": 10}'
.venv/bin/python tools/mcp_call.py call self.robot.set_trim '{"id": 1, "trim": -3}'
```

`/admin/*` 接口只允许本机访问。

## 无线升级固件

把 `firmware/build/xiaozhi.bin` 复制到 `robot-server/firmware/`，再写入 ELF 的 sha256：

```bash
sha256sum ../firmware/build/xiaozhi.elf > firmware/xiaozhi.elf.sha256
```

设备下次开机查询 OTA 时，发现 sha256 不同就会下载升级。

## 知识库

把 `.md` 或 `.txt` 放进 `knowledge/`，运行 `.venv/bin/python -m rag.ingest`（每次清空重建），再把 `config.yaml` 里 `rag.enabled` 改成 true。

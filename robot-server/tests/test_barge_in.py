"""说话时被打断：回声判断、VAD 的中途结果，以及 realtime 模式下整段流程。"""

import time

import numpy as np
from fastapi.testclient import TestClient

from agent.echo import is_echo
from asr.base import Transcript
from audio.opus import OpusEncoder
from audio.vad import VAD, EnergyModel
from llm.router import TextDelta
from main import create_app
from tests.conftest import ScriptedLLM, make_services
from tests.test_session import receive, run_until_tts_stop, warm_up

LOUD = (np.sin(np.arange(16000) * 2 * np.pi * 440 / 16000) * 0.3 * 32767).astype(np.int16).tobytes()  # 1 秒
SILENCE = b"\x00\x00" * 16000  # 1 秒


def test_is_echo():
    spoken = "从前有一座山，山里有座庙。庙里有个老和尚。"
    assert is_echo("山里有座庙", spoken, 0.5)
    assert is_echo("从前有一做山😔", spoken, 0.5)  # 识别有错字、带情绪标签也算
    assert not is_echo("停一下，我想问别的", spoken, 0.5)
    assert is_echo("嗯", spoken, 0.5)  # 太短，当噪声
    assert not is_echo("你好", "", 0.5)


def test_fillers_are_noise_not_barge_in():
    spoken = "嘿嘿，我超棒的！再摸摸头嘛汪！"
    for heard in ["Oh.", "Oh oh.", "Yeah.", "哦哦", "嗯嗯", "呜汪"]:
        assert is_echo(heard, spoken, 0.5), heard
    assert not is_echo("哦，停一下", spoken, 0.5)  # 语气词后面有实际内容，照常判断
    assert not is_echo("stop talking", spoken, 0.5)


def test_vad_partial(config):
    vad = VAD(config.vad, EnergyModel())
    assert vad.feed(LOUD[: len(LOUD) // 2]) is None
    assert vad.in_speech and vad.segment == 1
    assert 400 <= vad.speech_ms <= 500
    assert len(vad.partial()) == int(vad.speech_ms * 16) * 2 + 512 * 2  # 到目前为止的 PCM，含触发的那一块
    assert vad.feed(SILENCE) is not None
    assert not vad.in_speech and vad.speech_ms == 0 and vad.partial() == b""


class SequenceASR:
    def __init__(self, texts):
        self.texts = list(texts)
        self.calls = 0

    async def transcribe(self, pcm16k: bytes) -> Transcript:
        self.calls += 1
        return Transcript(self.texts.pop(0) if self.texts else "")


class LongTTS:
    """每句话合成 seconds 秒静音，模拟说一段长话。"""

    def __init__(self, seconds: float):
        self.seconds = seconds

    async def stream(self, text: str):
        for _ in range(int(self.seconds * 10)):
            yield b"\x00\x00" * 2400  # 100ms


def send(ws, encoder, pcm):
    for packet in encoder.encode(pcm):
        ws.send_bytes(packet)


def receive_until(ws, predicate):
    while True:
        message = receive(ws)
        if isinstance(message, dict) and predicate(message):
            return message


def test_user_interrupts_speech(config):
    llm = ScriptedLLM([
        [TextDelta("[happy]从前有一座山，山里有座庙。")],
        [TextDelta("[happy]好的，不讲了。")],
    ])
    services = make_services(config, llm)
    services.asr = SequenceASR(["讲个故事", "停一下", "停一下不要讲了"])
    services.tts = LongTTS(5)
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "start", "mode": "realtime"})
            encoder = OpusEncoder(16000)
            send(ws, encoder, LOUD + SILENCE)
            receive_until(ws, lambda m: m.get("state") == "sentence_start")

            started = time.monotonic()
            send(ws, encoder, LOUD)  # 它还在说，用户开口
            receive_until(ws, lambda m: m.get("type") == "tts" and m.get("state") == "stop")
            assert time.monotonic() - started < 3  # 没等 5 秒的话说完就停了

            send(ws, encoder, SILENCE)  # 用户说完
            events = run_until_tts_stop(ws)

    texts = [e for e in events if isinstance(e, dict)]
    assert texts[0]["type"] == "stt" and texts[0]["text"] == "停一下不要讲了"
    assert [e["text"] for e in texts if e.get("state") == "sentence_start"] == ["好的，不讲了。"]
    assert services.asr.calls == 3


def test_echo_does_not_interrupt(config):
    llm = ScriptedLLM([[TextDelta("[happy]从前有一座山，山里有座庙。")]])
    services = make_services(config, llm)
    services.asr = SequenceASR(["讲个故事", "山里有座庙"])
    services.tts = LongTTS(2)
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "start", "mode": "realtime"})
            encoder = OpusEncoder(16000)
            send(ws, encoder, LOUD + SILENCE)
            receive_until(ws, lambda m: m.get("state") == "sentence_start")

            started = time.monotonic()
            send(ws, encoder, LOUD + SILENCE)  # 喇叭的回声
            receive_until(ws, lambda m: m.get("type") == "tts" and m.get("state") == "stop")
            assert time.monotonic() - started > 1  # 照常说完，没被回声打断
            time.sleep(0.3)

    assert services.asr.calls == 2  # 回声那段只识别了一次，没有变成新的一轮
    assert llm.rounds == []


def test_gate_drops_noise_before_llm(config):
    llm = ScriptedLLM([[TextDelta("[happy]好！")]])
    services = make_services(config, llm)
    services.asr = SequenceASR(["嗯嗯", "点个头"])
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "start", "mode": "auto"})
            encoder = OpusEncoder(16000)
            send(ws, encoder, LOUD + SILENCE + LOUD + SILENCE)
            events = run_until_tts_stop(ws)

    stt = [e["text"] for e in events if isinstance(e, dict) and e["type"] == "stt"]
    assert stt == ["点个头"]  # “嗯嗯”被闸门丢掉，没发 stt，也没问大模型
    assert len(llm.requests) == 1
    assert [m["content"] for m in services.agent._memory.recent("aa:bb", 10)] == ["点个头", "好！"]


def test_gate_unclear_only_glances(config, monkeypatch):
    import protocol.session

    monkeypatch.setattr(protocol.session, "GLANCE_S", 0.05)
    config.gate.attention_window_s = 0  # 刚开始听就算窗口外
    llm = ScriptedLLM([])
    services = make_services(config, llm)
    services.asr = SequenceASR(["坐下"])
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "start", "mode": "auto"})
            send(ws, OpusEncoder(16000), LOUD + SILENCE)
            first = receive_until(ws, lambda m: m.get("type") == "llm")
            second = receive_until(ws, lambda m: m.get("type") == "llm")

    assert (first["emotion"], second["emotion"]) == ("confused", "neutral")
    assert llm.requests == []

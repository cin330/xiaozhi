import asyncio

from protocol.session import TtsSpeaker


class FakeSession:
    session_id = "s"

    def __init__(self) -> None:
        self.speaking = False
        self.sent: list[str] = []
        self.audio_bytes = 0

    async def send_json(self, message: dict) -> None:
        if message.get("state") == "sentence_start":
            self.sent.append(message["text"])

    async def send_audio(self, packet: bytes) -> None:
        self.audio_bytes += len(packet)

    def note_spoken(self, sentence: str) -> None:
        pass

    def on_speech_finished(self) -> None:
        self.speaking = False


class SlowTTS:
    """每句合成要 0.3 秒，记下每句什么时候开始合成。"""

    def __init__(self) -> None:
        self.started: dict[str, float] = {}

    async def stream(self, text: str):
        self.started[text] = asyncio.get_running_loop().time()
        await asyncio.sleep(0.3)
        yield b"\x00\x00" * 2400


def test_next_sentence_synthesized_while_previous_plays():
    async def run():
        session, tts = FakeSession(), SlowTTS()
        speaker = TtsSpeaker(session, tts)
        t0 = asyncio.get_running_loop().time()
        await speaker.say("第一句。")
        await speaker.say("第二句。")
        await speaker.finish()
        return session, tts, asyncio.get_running_loop().time() - t0

    session, tts, elapsed = asyncio.run(run())
    assert session.sent == ["第一句。", "第二句。"]
    assert session.audio_bytes > 0
    assert tts.started["第二句。"] - tts.started["第一句。"] < 0.1
    assert elapsed < 0.55  # 串行合成至少要 0.6 秒

"""把大模型的流式输出整理成要说的句子：去掉 <think> 段、解析开头的情绪标签、按标点分句。"""

from __future__ import annotations

import re

# 发给设备的情绪名，设备端 EyeDisplay 会映射到几种眼型
EMOTIONS = ("neutral", "happy", "sad", "angry", "surprised", "thinking", "confused", "sleepy", "loving")

_SENTENCE_ENDS = "。！？!?；;\n…"
_TRAILING = "”\"」』）)"
_COMMAS = "，,"
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF️]")
_MARKDOWN = re.compile(r"[*#`>|_~]")
_SPEAKABLE = re.compile(r"[\w一-鿿]")

_THINK_OPEN = "<think>"
_THINK_CLOSE = "</think>"


def clean_for_speech(text: str) -> str:
    text = _EMOJI.sub("", text)
    text = _MARKDOWN.sub("", text)
    text = text.strip()
    return text if _SPEAKABLE.search(text) else ""


class ThinkFilter:
    """去掉 <think>...</think>，标签可能被切在两个 chunk 之间。"""

    def __init__(self) -> None:
        self._buf = ""
        self._inside = False

    def feed(self, text: str) -> str:
        self._buf += text
        out = []
        while True:
            if self._inside:
                end = self._buf.find(_THINK_CLOSE)
                if end == -1:
                    self._buf = self._buf[-(len(_THINK_CLOSE) - 1):]
                    return "".join(out)
                self._buf = self._buf[end + len(_THINK_CLOSE):]
                self._inside = False
            else:
                start = self._buf.find(_THINK_OPEN)
                if start == -1:
                    keep = _partial_prefix(self._buf, _THINK_OPEN)
                    out.append(self._buf[: len(self._buf) - keep])
                    self._buf = self._buf[len(self._buf) - keep:]
                    return "".join(out)
                out.append(self._buf[:start])
                self._buf = self._buf[start + len(_THINK_OPEN):]
                self._inside = True

    def flush(self) -> str:
        text = "" if self._inside else self._buf
        self._buf = ""
        self._inside = False
        return text


def _partial_prefix(text: str, tag: str) -> int:
    """text 末尾有多长可能是 tag 的开头。"""
    for n in range(min(len(tag) - 1, len(text)), 0, -1):
        if tag.startswith(text[-n:]):
            return n
    return 0


class SentenceSplitter:
    """遇到句末标点就切一句；第一句太长时在逗号处提前切，尽快出声。"""

    def __init__(self, first_cut_len: int = 12) -> None:
        self._buf = ""
        self._first_done = False
        self._first_cut_len = first_cut_len

    def feed(self, text: str) -> list[str]:
        self._buf += text
        out: list[str] = []
        while True:
            idx = next((i for i, ch in enumerate(self._buf) if ch in _SENTENCE_ENDS), -1)
            if idx == -1:
                if not self._first_done and len(self._buf) >= self._first_cut_len:
                    comma = max(self._buf.rfind(c) for c in _COMMAS)
                    if comma >= 4:
                        self._emit(self._buf[: comma + 1], out)
                        self._buf = self._buf[comma + 1:]
                        continue
                return out
            end = idx
            while end + 1 < len(self._buf) and self._buf[end + 1] in _SENTENCE_ENDS + _TRAILING:
                end += 1
            self._emit(self._buf[: end + 1], out)
            self._buf = self._buf[end + 1:]

    def flush(self) -> list[str]:
        out: list[str] = []
        self._emit(self._buf, out)
        self._buf = ""
        return out

    def _emit(self, sentence: str, out: list[str]) -> None:
        sentence = clean_for_speech(sentence)
        if sentence:
            out.append(sentence)
            self._first_done = True


class TextPipeline:
    """一轮对话用一个。feed 返回 [("emotion", 名字) 或 ("sentence", 句子)]。"""

    def __init__(self) -> None:
        self._think = ThinkFilter()
        self._splitter = SentenceSplitter()
        self._head = ""
        self._at_start = True
        self.emotion_sent = False
        self.spoken: list[str] = []

    def begin_round(self) -> None:
        """每次请求大模型（包括工具调用之后的那次）前调用，新一段输出开头可能又带情绪标签。"""
        self._at_start = True
        self._head = ""

    def feed(self, delta: str) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        text = self._think.feed(delta)
        if self._at_start:
            text = self._take_emotion(text, out)
            if self._at_start:
                return out
        self._split(text, out)
        return out

    def flush(self) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        text = self._think.flush()
        if self._at_start:
            self._head += text
            text = self._head.lstrip()
            self._at_start = False
            self._head = ""
            if text:
                self._ensure_emotion(out)
        self._split(text, out)
        for sentence in self._splitter.flush():
            out.append(("sentence", sentence))
            self.spoken.append(sentence)
        return out

    def _take_emotion(self, text: str, out: list[tuple[str, str]]) -> str:
        self._head += text
        head = self._head.lstrip()
        if not head:
            return ""
        if head[0] in "[【":
            close = min((i for i in (head.find("]"), head.find("】")) if i != -1), default=-1)
            if close == -1:
                if len(head) < 20:
                    return ""  # 标签还没收完
                rest = head
            else:
                tag = head[1:close].strip().lower()
                rest = head[close + 1:]
                if tag in EMOTIONS:
                    out.append(("emotion", tag))
                    self.emotion_sent = True
                else:
                    rest = head
        else:
            rest = head
        self._at_start = False
        self._head = ""
        self._ensure_emotion(out)
        return rest

    def _ensure_emotion(self, out: list[tuple[str, str]]) -> None:
        # 没写标签也要把设备从 thinking 的眼型切回来
        if not self.emotion_sent:
            out.append(("emotion", "neutral"))
            self.emotion_sent = True

    def _split(self, text: str, out: list[tuple[str, str]]) -> None:
        if not text:
            return
        for sentence in self._splitter.feed(text):
            out.append(("sentence", sentence))
            self.spoken.append(sentence)

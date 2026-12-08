"""把大模型的流式输出整理成要说的句子：去掉 <think> 段、解析开头的情绪标签、去掉括号里的动作描写、按标点分句。"""

from __future__ import annotations

import re
from typing import Iterable

# 发给设备的情绪名，设备端 EyeDisplay 会映射到几种眼型
EMOTIONS = ("neutral", "happy", "sad", "angry", "surprised", "thinking", "confused", "sleepy", "loving")
# 大模型判断这句话不是对它说的，只回这个标签，什么都不说
SILENT = "silent"

# 大模型偶尔自创标签：意思相近的换成能显示的眼型；认不出但像标签的当 neutral。标签本身都不读出来
_TAG_ALIASES = {
    "cute": "loving", "shy": "loving", "love": "loving", "撒娇": "loving", "害羞": "loving", "喜欢": "loving",
    "excited": "happy", "proud": "happy", "playful": "happy", "joy": "happy",
    "开心": "happy", "高兴": "happy", "得意": "happy", "兴奋": "happy",
    "upset": "sad", "worried": "sad", "hurt": "sad", "委屈": "sad", "难过": "sad", "伤心": "sad",
    "mad": "angry", "生气": "angry",
    "scared": "surprised", "shocked": "surprised", "惊讶": "surprised", "害怕": "surprised",
    "curious": "thinking", "好奇": "thinking", "思考": "thinking",
    "puzzled": "confused", "疑惑": "confused",
    "tired": "sleepy", "困": "sleepy",
    "calm": "neutral", "平静": "neutral",
}
_TAG_LIKE = re.compile(r"[a-z_\- ]{1,15}|[一-鿿]{1,4}")
# 工具调用或 JSON 漏进了正文（本地小模型偶尔会）。clean_for_speech 已经删掉了 _ 和 >
_UNSPOKEN = re.compile(r"[^\w一-鿿]")
_LEAK = re.compile(r"[{}]|</?\s*(toolcall|tool call|function|think)|\"\w+\"\s*:")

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


class StageFilter:
    """去掉括号里的动作描写：（摇摇尾巴）、(wag)、【歪头】、[眨眼]、*趴下*。括号可能被切在两个 chunk 之间。

    一直没闭合的：超过 max_len 字就当普通文字放出来，到最后还没闭合就丢掉。
    """

    _PAIRS = {"（": "）", "(": ")", "【": "】", "[": "]", "*": "*"}

    def __init__(self, max_len: int = 30) -> None:
        self._max_len = max_len
        self._buf = ""
        self._close: str | None = None

    def feed(self, text: str) -> str:
        out = []
        for ch in text:
            if self._close is None:
                if ch in self._PAIRS:
                    self._close = self._PAIRS[ch]
                    self._buf = ch
                else:
                    out.append(ch)
                continue
            self._buf += ch
            if ch == self._close:
                self._close, self._buf = None, ""
            elif len(self._buf) > self._max_len:
                out.append(self._buf)
                self._close, self._buf = None, ""
        return "".join(out)

    def flush(self) -> str:
        self._close, self._buf = None, ""
        return ""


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
    """一轮对话用一个。feed 返回 [("emotion", 名字) 或 ("sentence", 句子)]。

    banned_phrases：句子里出现就整句丢掉；max_sentences：说满这么多句（逗号处提前切出的半句不算）后面都丢掉，0 不限；
    strip_words：只删掉这些字和紧跟的省略号、逗号；speaker_names：句首的“十二：”这类说话人前缀删掉。
    开头是 [silent] 时整轮不说话，只把眼睛切回 neutral。
    """

    def __init__(
        self,
        banned_phrases: Iterable[str] = (),
        max_sentences: int = 0,
        strip_words: Iterable[str] = (),
        speaker_names: Iterable[str] = (),
    ) -> None:
        self._think = ThinkFilter()
        self._stage = StageFilter()
        self._splitter = SentenceSplitter()
        self._head = ""
        self._at_start = True
        self._banned = tuple(p for p in banned_phrases if p)
        self._max_sentences = max_sentences
        words = [re.escape(w) for w in strip_words if w]
        self._strip = re.compile(f"(?:{'|'.join(words)})+[…，,.。~～]*") if words else None
        names = [re.escape(n) for n in speaker_names if n]
        self._speaker = re.compile(f"^(?:{'|'.join(names)})\\s*[：:]\\s*") if names else None
        self._sentences = 0
        self.emotion = ""  # 这一轮第一次发出的情绪（没写标签时是 neutral），写进记忆
        self.silent = False
        self.leaked = False
        self.spoken: list[str] = []
        self.dropped: list[str] = []

    @property
    def emotion_sent(self) -> bool:
        return bool(self.emotion)

    def begin_round(self) -> None:
        """每次请求大模型（包括工具调用之后的那次）前调用，新一段输出开头可能又带情绪标签。"""
        self._at_start = True
        self._head = ""
        self._stage = StageFilter()

    def feed(self, delta: str) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        text = self._think.feed(delta)
        if self._at_start:
            text = self._take_emotion(text, out)
            if self._at_start:
                return out
        self._split(self._stage.feed(text), out)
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
        self._split(self._stage.feed(text) + self._stage.flush(), out)
        for sentence in self._splitter.flush():
            self._accept(sentence, out)
        return out

    def _take_emotion(self, text: str, out: list[tuple[str, str]]) -> str:
        self._head += text
        head = self._head.lstrip()
        if not head:
            return ""
        rest = head
        if head[0] in "[【":
            close = min((i for i in (head.find("]"), head.find("】")) if i != -1), default=-1)
            if close == -1 and len(head) < 20:
                return ""  # 标签还没收完
            if close != -1:
                tag = head[1:close].strip().lower()
                if tag == SILENT:
                    self.silent = True
                    tag = "neutral"
                tag = _TAG_ALIASES.get(tag, tag)
                if tag in EMOTIONS:
                    self._send_emotion(tag, out)
                    rest = head[close + 1:]
                elif _TAG_LIKE.fullmatch(tag):
                    rest = head[close + 1:]  # 认不出的标签不读出来，下面补 neutral
        self._at_start = False
        self._head = ""
        self._ensure_emotion(out)
        return rest

    def _send_emotion(self, name: str, out: list[tuple[str, str]]) -> None:
        out.append(("emotion", name))
        self.emotion = self.emotion or name

    def _ensure_emotion(self, out: list[tuple[str, str]]) -> None:
        # 没写标签也要把设备从 thinking 的眼型切回来
        if not self.emotion:
            self._send_emotion("neutral", out)

    def _split(self, text: str, out: list[tuple[str, str]]) -> None:
        if not text:
            return
        for sentence in self._splitter.feed(text):
            self._accept(sentence, out)

    def _repeated(self, sentence: str) -> bool:
        """调完工具的下一次请求常把前面的话再说一遍，切句的位置还可能不一样，所以去掉标点按内容比。"""
        said = _UNSPOKEN.sub("", "".join(self.spoken))
        core = _UNSPOKEN.sub("", sentence)
        return bool(core) and core in said

    def _accept(self, sentence: str, out: list[tuple[str, str]]) -> None:
        if self._speaker is not None:
            sentence = clean_for_speech(self._speaker.sub("", sentence))
        if self._strip is not None:
            sentence = clean_for_speech(self._strip.sub("", sentence))
        if not sentence:
            return
        if _LEAK.search(sentence):
            self.dropped.append(sentence)
            if not self.leaked:
                self.leaked = True
                out.append(("emotion", "confused"))
            return
        if (
            self.silent
            or self._repeated(sentence)
            or (self._max_sentences and self._sentences >= self._max_sentences)
            or any(p in sentence for p in self._banned)
        ):
            self.dropped.append(sentence)
            return
        out.append(("sentence", sentence))
        self.spoken.append(sentence)
        if sentence.rstrip(_TRAILING)[-1:] in _SENTENCE_ENDS:
            self._sentences += 1

from agent.gate import judge
from asr.base import Transcript
from asr.sensevoice import parse
from config import GateConfig

CFG = GateConfig()


def test_sensevoice_tags_parsed_not_spoken():
    t = parse("<|zh|><|SAD|><|Speech|><|withitn|>今天好累啊。")
    assert t == Transcript("今天好累啊。", "zh", "SAD", "Speech")
    # 随机噪声实测会被识别成韩语
    assert parse("<|ko|><|NEUTRAL|><|Speech|><|withitn|>그.").lang == "ko"
    assert parse("<|nospeech|><|Event_UNK|>").text == ""


def test_drops_noise_by_tags_and_length():
    assert judge(Transcript("了", lang="nospeech"), CFG, 0)[0] == "drop"
    assert judge(Transcript("啦啦啦啦啦啦", lang="zh", event="BGM"), CFG, 0)[0] == "drop"
    assert judge(Transcript("잠이.", lang="ko"), CFG, 0)[0] == "drop"
    for text in [".", "Oh.", "Okay.", "嗯嗯", "哈哈哈哈", "喂。", "666."]:
        assert judge(Transcript(text, lang="zh"), CFG, 0)[0] == "drop", text


def test_attention_window():
    short = Transcript("跑吧", lang="zh")
    assert judge(short, CFG, 5)[0] == "accept"
    assert judge(short, CFG, 0)[0] == "accept"
    assert judge(short, CFG, 31)[0] == "unclear"
    assert judge(short, CFG, None)[0] == "unclear"
    # 窗口外：叫了名字（识别常写成数字），或者话够长，就接
    assert judge(Transcript("你好，12。", lang="zh"), CFG, 300)[0] == "accept"
    assert judge(Transcript("我今天考试考砸了", lang="zh"), CFG, 300)[0] == "accept"
    # 有“你”或者是问句，像在跟谁说话，交给大模型判断
    assert judge(Transcript("你信不信我？", lang="zh"), CFG, 300)[0] == "accept"
    assert judge(Transcript("我是谁？", lang="zh"), CFG, 300)[0] == "accept"


def test_empty_lang_not_judged_and_disabled_gate():
    assert judge(Transcript("点个头"), CFG, 0)[0] == "accept"  # 别的 ASR 不给语种
    assert judge(Transcript(".", lang="ko"), GateConfig(enabled=False), None)[0] == "accept"

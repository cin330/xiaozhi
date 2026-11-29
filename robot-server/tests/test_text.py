from agent.text import SentenceSplitter, TextPipeline, ThinkFilter, clean_for_speech


def feed_all(pipeline: TextPipeline, chunks: list[str]) -> list[tuple[str, str]]:
    out = []
    for chunk in chunks:
        out += pipeline.feed(chunk)
    return out + pipeline.flush()


def test_emotion_tag_split_across_chunks():
    out = feed_all(TextPipeline(), ["[ha", "ppy]你好呀", "！今天想", "做什么？"])
    assert out == [("emotion", "happy"), ("sentence", "你好呀！"), ("sentence", "今天想做什么？")]


def test_missing_tag_falls_back_to_neutral():
    out = feed_all(TextPipeline(), ["好的。"])
    assert out == [("emotion", "neutral"), ("sentence", "好的。")]


def test_unknown_tag_is_spoken_as_text_and_neutral_sent():
    out = feed_all(TextPipeline(), ["[开心]好的。"])
    assert out[0] == ("emotion", "neutral")
    assert out[1][0] == "sentence"


def test_emotion_only_once_per_turn_but_tag_stripped_each_round():
    pipeline = TextPipeline()
    out = feed_all(pipeline, ["[happy]好。"])
    pipeline.begin_round()
    out += feed_all(pipeline, ["[sad]再见。"])
    assert ("emotion", "happy") in out and ("emotion", "sad") in out
    assert pipeline.spoken == ["好。", "再见。"]


def test_think_block_removed_across_chunks():
    f = ThinkFilter()
    text = f.feed("<thi") + f.feed("nk>先想想</th") + f.feed("ink>答案") + f.flush()
    assert text == "答案"


def test_first_sentence_cut_at_comma_when_long():
    s = SentenceSplitter(first_cut_len=12)
    assert s.feed("今天天气很不错呀，我们一起出去走走吧") == ["今天天气很不错呀，"]
    assert s.flush() == ["我们一起出去走走吧"]


def test_clean_strips_markdown_and_emoji():
    assert clean_for_speech("**好的** 😀") == "好的"
    assert clean_for_speech("……") == ""

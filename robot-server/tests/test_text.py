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


def test_made_up_tags_are_mapped_or_neutral_and_never_spoken():
    # 真机记录里出现过 [委屈] 被读出来、[cute] 不在眼型里
    assert feed_all(TextPipeline(), ["[委屈] 呜，我脑子小嘛。"]) == [("emotion", "sad"), ("sentence", "呜，我脑子小嘛。")]
    assert feed_all(TextPipeline(), ["[cute]饿！"]) == [("emotion", "loving"), ("sentence", "饿！")]
    assert feed_all(TextPipeline(), ["[wiggle] 好的。"]) == [("emotion", "neutral"), ("sentence", "好的。")]
    # 不像标签的方括号开头不当标签，里面的字当动作描写删掉
    assert feed_all(TextPipeline(), ["[这里是一大段不像标签的话呀]好的。"]) == [("emotion", "neutral"), ("sentence", "好的。")]


def test_silent_says_nothing_but_resets_eyes():
    pipeline = TextPipeline()
    out = feed_all(pipeline, ["[sil", "ent]", "其实我想说点什么。"])
    assert out == [("emotion", "neutral")]
    assert pipeline.silent and pipeline.spoken == []


def test_stage_directions_removed_across_chunks():
    pipeline = TextPipeline()
    out = feed_all(pipeline, ["[happy]（摇摇", "尾巴。）好呀！", "*趴下*我等你(笑)。"])
    assert [s for kind, s in out if kind == "sentence"] == ["好呀！", "我等你。"]


def test_unclosed_bracket_long_text_is_kept():
    pipeline = TextPipeline()
    out = feed_all(pipeline, ["[happy]我觉得(这句话没有右括号而且很长很长很长很长很长很长很长很长很长很长。"])
    assert [s for kind, s in out if kind == "sentence"] == ["我觉得(这句话没有右括号而且很长很长很长很长很长很长很长很长很长很长。"]


def test_tool_call_leak_dropped_and_eyes_confused():
    pipeline = TextPipeline()
    out = feed_all(pipeline, ['[happy]好呀！<tool_call>{"name": "self_robot_play_action"}</tool_call>'])
    assert out == [("emotion", "happy"), ("sentence", "好呀！"), ("emotion", "confused")]
    assert pipeline.leaked


def test_speaker_prefix_removed():
    pipeline = TextPipeline(speaker_names=["十二"])
    out = feed_all(pipeline, ["[happy]十二：我在呢！"])
    assert [s for kind, s in out if kind == "sentence"] == ["我在呢！"]


def test_emotion_recorded_for_memory():
    pipeline = TextPipeline()
    feed_all(pipeline, ["好的。"])
    assert pipeline.emotion == "neutral"
    pipeline = TextPipeline()
    feed_all(pipeline, ["[sad]好吧。"])
    assert pipeline.emotion == "sad"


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


def test_banned_phrase_drops_whole_sentence():
    pipeline = TextPipeline(banned_phrases=["为你服务"])
    out = feed_all(pipeline, ["[happy]汪！我随时为你服务。", "摸摸我。"])
    assert out == [("emotion", "happy"), ("sentence", "汪！"), ("sentence", "摸摸我。")]
    assert pipeline.dropped == ["我随时为你服务。"]


def test_max_sentences_ignores_comma_fragments():
    pipeline = TextPipeline(max_sentences=2)
    out = feed_all(pipeline, ["[happy]今天天气真不错呀，我们出去", "玩吧！好不好？", "我想吃零食。"])
    assert [s for kind, s in out if kind == "sentence"] == ["今天天气真不错呀，", "我们出去玩吧！", "好不好？"]
    assert pipeline.dropped == ["我想吃零食。"]


def test_strip_words_removes_only_the_word():
    pipeline = TextPipeline(strip_words=["呜"])
    out = feed_all(pipeline, ["[sad]呜……那我趴你旁边。", "呜呜。", "好呜，摸摸我。"])
    assert [s for kind, s in out if kind == "sentence"] == ["那我趴你旁边。", "好摸摸我。"]

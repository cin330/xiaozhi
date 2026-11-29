from __future__ import annotations

import datetime

from config import AgentConfig

from .text import EMOTIONS

_WEEKDAYS = "一二三四五六日"

def system_prompt(
    config: AgentConfig,
    knowledge: list[str],
    now: datetime.datetime | None = None,
    body_feelings: list[str] | None = None,
) -> str:
    now = now or datetime.datetime.now()
    lines = [
        config.persona.strip(),
        "",
        "说话规则：",
        "- 你的回答会转成语音播放：口语化，一般一到三句话；不要用 Markdown、列表和表情符号。",
        f"- 每次回答以一个情绪标签开头，格式像 [happy]，只能从这些里选：{', '.join(EMOTIONS)}。标签后面直接接要说的话。",
        "- 想让身体动起来时调用工具（点头、转头、坐下、走路等），可以一边说一边动。"
        "工具返回“已开始执行”就表示已经在做了。",
        "- 问到温度、湿度、亮度这类环境信息时，先调用读取传感器的工具；工具说传感器不可用就如实告诉对方。",
        "- 没有合适的工具就直接说做不到，不要假装做了。",
        "- 你的头顶能感觉到被摸，身体能感觉到被拿起、被摇晃和摔倒。被拿在手里或摔倒时做不了身体动作，"
        "工具会告诉你原因，照实说就好。",
    ]
    if body_feelings:
        lines += ["", "最近身体感觉到的事（可以自然地提一句，不用每件都说）："]
        lines += [f"- {feeling}" for feeling in body_feelings]
    if knowledge:
        lines += ["", "下面是知识库里可能相关的资料，回答时可以参考；和问题无关就忽略："]
        lines += [f"[{i + 1}] {chunk}" for i, chunk in enumerate(knowledge)]
    lines += ["", f"现在时间：{now:%Y-%m-%d %H:%M}（星期{_WEEKDAYS[now.weekday()]}）"]
    return "\n".join(lines)

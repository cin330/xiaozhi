"""机器狗身体感觉到的事件（头顶触摸、机身 IMU、星火的接近传感器）。

事件名和固件 main/boards/robot-dog/robot_events.h 约定一致，改名要两边一起改。
固件已经在本地做过反射（眼睛和小动作），这里只决定说不说话、怎么说：
- 空闲时，固件对少数事件借用唤醒词入口发 "robot_event:<名字>"，这里用 instruction 主动说一句；
- 对话中，固件发 MCP 通知 notifications/robot_event。speak_in_conversation 的事件，如果这时没在说话就主动说一句；
  其它的只记下来，作为下一轮对话的上下文。
"""

from __future__ import annotations

from dataclasses import dataclass

WAKE_PREFIX = "robot_event:"
NOTIFICATION_METHOD = "notifications/robot_event"


@dataclass(frozen=True)
class RobotEvent:
    description: str              # 放进提示词的“最近身体感觉”
    instruction: str | None       # 主动说话时给大模型的指令；None 表示不主动说
    speak_in_conversation: bool = False


EVENTS: dict[str, RobotEvent] = {
    "approach": RobotEvent(
        "有人走到你面前",
        "（有人走到你面前了。主动跟对方打个招呼，一句话就好，可以顺便看看他或摇摇身体。）",
    ),
    "head_tap": RobotEvent("用户轻轻拍了一下你的头", None),
    "head_pat": RobotEvent(
        "用户在摸你的头",
        "（用户在摸你的头。用一句很短的话撒个娇，表现得很享受。）",
    ),
    "picked_up": RobotEvent(
        "你被用户拿起来了，四条腿悬空",
        "（你被拿起来了，四条腿悬空。用一句话表达惊讶或好奇，比如问要带你去哪。）",
        speak_in_conversation=True,
    ),
    "put_down": RobotEvent("你被放回桌上了", None),
    "shaken": RobotEvent(
        "你被摇晃了几下",
        "（你刚被晃了几下，有点晕。用一句话抗议或撒个娇。）",
        speak_in_conversation=True,
    ),
    "fallen": RobotEvent(
        "你摔倒了，自己站不起来",
        "（你摔倒了，自己站不起来。用一句话请对方把你扶起来。）",
        speak_in_conversation=True,
    ),
    "recovered": RobotEvent(
        "你被扶起来，重新站好了",
        "（你刚被扶起来重新站好了。用一句话道谢。）",
        speak_in_conversation=True,
    ),
}


def parse_wake_text(text: str) -> str | None:
    """唤醒入口带来的文字如果是身体事件，返回事件名。"""
    if text.startswith(WAKE_PREFIX):
        return text[len(WAKE_PREFIX):]
    return None

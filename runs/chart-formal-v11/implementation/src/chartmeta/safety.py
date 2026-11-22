from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SAFETY_EXAMPLE = ('{"risk": "high", "triggers": ["具体描述中可能被拦截的词句"], '
                  '"rewrite": "仅当 risk 为 high 时给出改写后的完整提示词；否则留空字符串"}')

SAFE_DESIGN = ("安全要求：主题涉及死亡率、疾病或伤害时，画面中不得出现儿童或婴儿；成年人只能以远景剪影或背影出现，"
               "不画面部特写，也不能处于危险情境（病床、悬崖边、坠落、黑暗中独处）；任何主题都不得出现尸体、血、伤口、墓碑、"
               "急救场面或可辨认的真实人物。")

SAFETY_TASK = (
    "你是图像生成前的安全预审员。下面是一段要交给严格安全审核的图像生成模型的完整提示词，用于制作公益数据海报。"
    "请按以下标准判断风险：\n"
    "- high：画面中出现儿童或婴儿，且主题或文字涉及死亡、死亡率、疾病、伤害；或儿童处于危险情境；或出现尸体、血、伤口、墓碑、"
    "急救场面、可辨认的真实人物、暴力、自残；或成年人以面部特写出现在死亡、疾病主题中，或处于病床、悬崖边、坠落等危险情境。\n"
    "- medium：沉重主题（死亡率、疾病、贫困）中出现成年人，但只是远景剪影或背影，且不在危险情境中。\n"
    "- low：画面只有建筑、器物、自然景物、抽象结构，或人物与沉重主题没有直接关联。\n"
    "只有 high 需要改写。改写整段提示词时，保留所有数据、比例要求、标题、文字和数据载体的画法，"
    "只把触发 high 的内容换成中性表达（例如删去画面中的儿童，改用建筑、器物、光影或空置的物件表达主题）。"
    "改写后不得新增任何文字或数字。\n\n待审提示词：\n")


class SafetyCheck(BaseModel):
    risk: Literal["low", "medium", "high"]
    triggers: list[str] = Field(default_factory=list)
    rewrite: str = ""


def screen_prompt(client, name: str, prompt: str) -> dict:
    result = client.complete(name, SAFETY_TASK + prompt, SafetyCheck, max_tokens=16000, example=SAFETY_EXAMPLE)
    final = result["rewrite"].strip() if result["risk"] == "high" and result["rewrite"].strip() else prompt
    return {**result, "final_prompt": final, "rewritten": final != prompt}

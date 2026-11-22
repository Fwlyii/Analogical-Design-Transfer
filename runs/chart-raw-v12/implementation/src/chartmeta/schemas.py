from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Candidate(BaseModel):
    fillers: dict[str, str] = Field(description="每个槽位名 -> 新填充物的具体描述")
    encoding: Literal["none", "repeat", "crop"] = Field(description="替换路线的数值编码方式；其他路线填 none")
    style: str = Field(description="画面风格，例如扁平插画、写实摄影")
    key_action: str = Field(description="一句话：读者必须看到的核心视觉关系")
    constraint_reasons: list[str] = Field(description="逐条说明如何满足每个槽位约束")
    binding_explanation: str = Field(description="数据如何绑定在新物件上")
    first_read: str = Field(description="普通读者第一眼会理解成什么")


class TransferOutput(BaseModel):
    candidates: list[Candidate] = Field(min_length=3, max_length=3)


class CandidateScreen(BaseModel):
    candidate_index: int = Field(ge=0, le=2, description="对应输入候选编号，必须为0、1或2")
    constraints_ok: bool
    constraint_notes: str
    reader_read: str = Field(description="扮演普通读者，只看文字描述后会理解成什么")
    misread_risk: Literal["low", "medium", "high"]
    cliche: bool = Field(description="是否命中给定的套路清单或同等常见的套路")
    score: int = Field(ge=1, le=5, description="综合可读性与新意，1到5")


class ScreenOutput(BaseModel):
    screens: list[CandidateScreen] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def complete_indices(self):
        if {item.candidate_index for item in self.screens} != {0, 1, 2}:
            raise ValueError("Each candidate index 0, 1, 2 must appear exactly once")
        return self


class RawAudit(BaseModel):
    description: str
    has_text: bool = Field(description="图中是否有任何文字、字母、数字或类似文字的符号")
    text_seen: str
    single_complete_object: bool = Field(description="是否只有一个主体物件，且完整位于画面内、没有被裁切")
    upper_half_calm: bool = Field(description="画面上半部分是否平静、几乎没有物体和强纹理")
    uniform_texture: bool = Field(description="是否是铺满画面的均匀纹理，没有单一主体")
    background: str = Field(description="背景是什么：透明棋盘格、纯白、纯色、场景等")


class ValueItem(BaseModel):
    label: str
    value: float | None


class ValueReading(BaseModel):
    chart_type: str
    unit: str
    items: list[ValueItem]
    order_largest_to_smallest: list[str]
    legibility_problems: str


class BlindRead(BaseModel):
    objects_seen: str
    chart_type: str
    conclusion: str = Field(description="这张图想表达的结论")
    object_data_relation: str = Field(description="画面中的物件和数据之间有什么关系")
    unclear: str


class ReadJudgement(BaseModel):
    conclusion_correct: bool = Field(description="读者结论与预期信息方向一致")
    carrier_named: bool = Field(description="读者提到了设计中的载体物件或其明显同义物")
    metaphor_understood: int = Field(ge=0, le=2, description="0没看出隐喻，1部分，2明确理解物件与数据含义的关联")
    notes: str

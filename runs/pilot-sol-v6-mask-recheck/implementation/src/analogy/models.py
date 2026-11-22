from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

RelationType = Literal["irreversible_depletion", "monotonic_increasing", "monotonic_decreasing", "layered_accumulation", "cycle", "threshold", "part_whole", "conserved_transfer", "external_cause", "other"]
Channel = Literal["count", "length", "area", "position", "color", "shape", "motion", "texture", "other"]
NumericChannel = Literal["count", "length", "area", "position"]
Direction = Literal["more_means_larger", "more_means_smaller"]
Layout = Literal["unit_grid", "container_units", "split_transfer", "container_fill", "concentric_layers", "stacked_layers", "track_marker"]
Slot = Literal["unit", "container", "agent", "core", "layer", "marker", "shell"]

LAYOUTS: dict[str, dict] = {
    "unit_grid": {"required": {"unit"}, "optional": set(), "channels": {"count", "length"}},
    "container_units": {"required": {"unit", "container"}, "optional": set(), "channels": {"count"}},
    "split_transfer": {"required": {"unit", "container"}, "optional": set(), "channels": {"count"}},
    "container_fill": {"required": {"container"}, "optional": set(), "channels": {"area"}},
    "concentric_layers": {"required": {"core"}, "optional": {"shell"}, "channels": {"count"}},
    "stacked_layers": {"required": {"layer"}, "optional": {"core"}, "channels": {"count"}},
    "track_marker": {"required": {"marker"}, "optional": set(), "channels": {"position"}},
}

RELATION_LAYOUTS: dict[str, set[str]] = {
    "irreversible_depletion": {"unit_grid", "container_units", "container_fill"},
    "layered_accumulation": {"concentric_layers", "stacked_layers"},
    "conserved_transfer": {"split_transfer"},
    "part_whole": {"container_units", "container_fill", "split_transfer"},
    "cycle": {"track_marker"},
    "threshold": set(),
}


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ValueRange(Record):
    min: float
    max: float
    unit: str
    levels: int = Field(ge=2, le=8)

    @model_validator(mode="after")
    def ordered(self):
        if self.min >= self.max:
            raise ValueError("min must be smaller than max")
        return self


class Context(Record):
    medium: str
    audience: str


class Brief(Record):
    brief_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")
    metric: str
    value_range: ValueRange
    attributes: list[str] = Field(min_length=1)
    affect: list[str] = Field(default_factory=list)
    context: Context
    forbidden: list[str] = Field(default_factory=list)


class Relation(Record):
    source_property: str = Field(max_length=80)
    target_attribute: str = Field(max_length=40)
    relation_type: RelationType
    channel: Channel


class Extraction(Record):
    target: str = Field(max_length=40)
    source_surface: list[str] = Field(min_length=1, max_length=6)
    source_domain: str
    relations: list[Relation] = Field(min_length=1, max_length=3)
    why_it_works: str = Field(max_length=100)
    affect: list[str] = Field(max_length=3)
    cultural_assumptions: list[str] = Field(max_length=3)


class AbstractRelation(Record):
    role: str = Field(max_length=40)
    relation_type: RelationType
    channel: Channel


class Abstraction(Record):
    structure_name: str = Field(pattern=r"^[a-z]+(?:-[a-z]+)*$")
    abstract_description: str = Field(max_length=180)
    relations: list[AbstractRelation] = Field(min_length=1, max_length=3)
    fits_attributes: list[str] = Field(max_length=6)


class Guesses(Record):
    guesses: list[str] = Field(min_length=5, max_length=5)


class Mapping(Record):
    element: str = Field(max_length=40)
    role: str = Field(max_length=40)
    relation_type: RelationType
    channel: Channel
    meaning: str = Field(max_length=80)
    omitted: bool


class Encoding(Record):
    element: str = Field(max_length=40)
    channel: NumericChannel
    direction: Direction


class ScenePart(Record):
    slot: Slot
    hint: str = Field(min_length=1, max_length=60)


class Scene(Record):
    layout: Layout
    parts: list[ScenePart] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def slots_match_layout(self):
        spec = LAYOUTS[self.layout]
        slots = [part.slot for part in self.parts]
        if len(set(slots)) != len(slots):
            raise ValueError("Each slot may appear only once")
        missing = spec["required"] - set(slots)
        extra = set(slots) - spec["required"] - spec["optional"] - {"agent"}
        if missing or extra:
            raise ValueError(f"Layout {self.layout} requires {sorted(spec['required'])}, allows {sorted(spec['optional'] | {'agent'})}")
        return self


class NumericState(Record):
    value: float
    visual_amount: int = Field(ge=0, le=8)


class Candidate(Record):
    imagery: str = Field(min_length=1, max_length=40)
    domain: str
    visual_description: str = Field(min_length=5, max_length=180)
    mapping: list[Mapping] = Field(min_length=1, max_length=3)
    primary_encoding: Encoding
    scene: Scene
    numeric_states: list[NumericState] = Field(min_length=3, max_length=9)
    rationale: str = Field(max_length=100)

    @model_validator(mode="after")
    def channel_matches_layout(self):
        if self.primary_encoding.channel not in LAYOUTS[self.scene.layout]["channels"]:
            raise ValueError(f"Layout {self.scene.layout} cannot encode channel {self.primary_encoding.channel}")
        return self


class Candidates(Record):
    candidates: list[Candidate] = Field(min_length=1, max_length=8)


class Attribute(Record):
    relation_type: RelationType
    weight: Literal[1.0, 0.5]
    because: str = Field(max_length=80)


class Attributes(Record):
    required_relations: list[Attribute] = Field(min_length=1, max_length=3)


class AdaptedRelation(Record):
    role: str = Field(max_length=40)
    keep: bool
    target_role: str = Field(max_length=40)
    dropped_detail: str = Field(max_length=60)
    because: str = Field(max_length=60)


class Adaptation(Record):
    target_description: str = Field(min_length=5, max_length=180)
    relations: list[AdaptedRelation] = Field(min_length=1, max_length=3)


class Reading(Record):
    element: str = Field(max_length=40)
    relation_type: RelationType
    meaning: str = Field(max_length=80)


class Decode(Record):
    element: str = Field(max_length=40)
    direction: Direction
    readings: list[Reading] = Field(max_length=3)
    confidence: float = Field(ge=0, le=1)


class VisualDecode(Decode):
    visual_amounts: list[int | None] = Field(min_length=3, max_length=9)
    object_name: str = Field(max_length=40)
    object_confidence: float = Field(ge=0, le=1)


class RecoveryItem(Record):
    role: str = Field(max_length=40)
    recovered: bool
    why: str = Field(max_length=80)


class Recovery(Record):
    items: list[RecoveryItem] = Field(max_length=3)
    primary_recovered: bool


class VisualRecovery(Recovery):
    object_recovered: bool
    object_reason: str = Field(max_length=100)


class Glyph(Record):
    svg: str
    label: str


class PartGlyph(Record):
    slot: Slot
    svg: str


class SceneGlyphs(Record):
    parts: list[PartGlyph] = Field(min_length=1, max_length=4)


class Placement(Record):
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    width: float = Field(gt=0, le=100)
    height: float = Field(gt=0, le=100)

    @model_validator(mode="after")
    def fits_canvas(self):
        if self.x + self.width > 100 or self.y + self.height > 100:
            raise ValueError("Placement must fit within the canvas")
        return self


class SceneComposition(Record):
    context_svg: str
    unit_svg: str
    placements: list[Placement] = Field(min_length=2, max_length=8)
    recognition_cues: list[str] = Field(min_length=1, max_length=3)


class SceneAssembly(SceneComposition):
    mode: Literal["free", "stack", "rings"]
    stack_bottom: float = Field(default=92, ge=0, le=100)
    stack_center: float = Field(default=50, ge=0, le=100)
    stack_gap: float = Field(default=0, ge=0, le=3)
    cap_svg: str = '<svg><g/></svg>'
    cap_height: float = Field(default=0, ge=0, le=25)


class Review(Record):
    clarity: int = Field(ge=1, le=7)
    originality: int = Field(ge=1, le=7)
    cultural_fit: int = Field(ge=1, le=7)
    fatal_issue: bool
    comment: str

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictInt, StringConstraints

ToolId = Literal[
    "trend", "horizontal", "ray", "extended", "vertical", "parallel-channel", "regression-channel",
    "pitchfork", "schiff-pitchfork", "fib-retracement", "fib-extension", "fib-fan", "gann-fan",
    "gann-box", "rectangle", "ellipse", "triangle", "text", "flag",
]


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    t: StrictInt
    p: FiniteFloat


class DrawingStyle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    color: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    width: Annotated[FiniteFloat, Field(gt=0, le=32)]
    dash: bool


class Drawing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    tool: ToolId
    points: Annotated[list[Point], Field(min_length=15, max_length=15)]
    style: DrawingStyle
    locked: bool
    hidden: bool
    text: Annotated[str, StringConstraints(max_length=2000)] | None = None


class DrawingsPut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_version: Annotated[StrictInt, Field(ge=0)]
    drawings: Annotated[list[Drawing], Field(max_length=200)]


class DrawingsOut(BaseModel):
    version: int
    drawings: list[Drawing]

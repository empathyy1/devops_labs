from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GameInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=150, pattern=r"^[^\x00-\x1f]+$")
    status: Literal["planned", "playing", "completed", "dropped"]
    rating: int | None = Field(default=None, strict=True, ge=1, le=10)


class Game(GameInput):
    id: int

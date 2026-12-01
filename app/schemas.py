
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TrendPilotOutput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"

    topic: str = Field(min_length=1)
    platform: str
    tone: str
    audience: str

    research: dict[str, Any] = Field(default_factory=dict)
    research_summary: str = ""

    content_ideas: str = ""
    caption: str = ""
    hashtags: str = ""
    reel_script: str = ""
    titles: str = ""
    final_content: str = ""

    review: str = ""
    review_score: float | None = Field(
        default=None,
        ge=0,
        le=10
    )
    review_status: str = "pending"
    revision_count: int = Field(default=0, ge=0)

    execution_plan: str = ""

    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

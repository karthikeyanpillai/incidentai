from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.config import cfg
from app.security.redaction import clean


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    repository: str = "demo"
    title: str = Field("Application error", min_length=1, max_length=200)
    description: str = ""
    stack_trace: str = ""
    logs: str = ""
    severity: Literal["auto", "low", "medium", "high", "critical"] = "auto"
    provider: Literal["mock", "codex"] = Field(default_factory=lambda: cfg.ai_provider)
    dry_run: bool = True
    issue: int | None = Field(None, gt=0)

    @model_validator(mode="after")
    def check(self):
        if self.repository != "demo":
            if (
                not cfg.github_repo
                or self.repository != "https://github.com/" + cfg.github_repo
                or self.provider != "codex"
            ):
                raise ValueError("Repository unavailable")
        elif self.issue or not self.dry_run:
            raise ValueError("Demo requires dry run")
        if not any([self.description, self.stack_trace, self.logs, self.issue]):
            raise ValueError("Missing evidence")
        if not self.dry_run and cfg.dry_run:
            raise ValueError("Live writes disabled")
        for key in ("title", "description", "stack_trace", "logs"):
            setattr(self, key, clean(getattr(self, key)))
        return self


class Detail(BaseModel):
    id: str
    state: str
    created: float
    data: dict
    timeline: list[dict]


class Analysis(BaseModel):
    facts: list[str]
    hypothesis: str
    assumptions: list[str]
    heuristic_confidence: float
    file: str
    function: str
    plan: str


class Regression(BaseModel):
    code: str


class Patch(BaseModel):
    old: str
    new: str
    explanation: str

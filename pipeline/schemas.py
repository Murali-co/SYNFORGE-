"""Validated shared data contracts. No inference output is trusted without parsing."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Sample(BaseModel):
    model_config = ConfigDict(extra='forbid')
    instruction: str = Field(min_length=12, max_length=1200)
    response: str = Field(min_length=8, max_length=3000)
    domain: str = Field(min_length=2, max_length=100)
    difficulty: Literal['easy', 'medium', 'hard']
    reference_id: str = Field(default='', max_length=100)
    persona: str = Field(default='technician', max_length=80)

    @field_validator('instruction', 'response')
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError('Blank text')
        return value.strip()

class Critique(BaseModel):
    relevance: int = Field(ge=0, le=5)
    clarity: int = Field(ge=0, le=5)
    completeness: int = Field(ge=0, le=5)
    apparent_correctness: int = Field(ge=0, le=5)
    problems: list[str] = Field(default_factory=list)
    suggestion: str = ''

    @property
    def score(self) -> float:
        return round(20 * (self.relevance + self.clarity + self.completeness + self.apparent_correctness) / 4, 2)

class Request(BaseModel):
    domain: str = Field(default='automotive diagnostics', min_length=2, max_length=100)
    topic: str = Field(default='OBD-II codes', min_length=2, max_length=200)
    difficulty: Literal['easy', 'medium', 'hard', 'mixed'] = 'mixed'
    count: int = Field(default=10, ge=1, le=500)
    mode: Literal['single_prompt', 'generator_only', 'full'] = 'full'
    threshold: float = Field(default=70, ge=0, le=100)
    max_revisions: int = Field(default=2, ge=0, le=2)
    require_reference: bool = False
    max_candidates: int | None = Field(default=None, ge=1, le=2000)

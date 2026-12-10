"""Typed public contracts. Amounts are monetary minor units (cents)."""
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

class ChannelConstraint(BaseModel):
    model_config = ConfigDict(extra='forbid')
    channel: Literal['search','social','ctv','display','audio']
    eligible: bool = True
    min_pct: int = Field(ge=0,le=100)
    max_pct: int = Field(ge=0,le=100)

class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=3,max_length=90)
    client: str = Field(min_length=2,max_length=90)
    objective: Literal['conversions','reach','traffic'] = 'conversions'
    market: str = Field(min_length=2,max_length=80)
    audience: str = Field(min_length=3,max_length=160)
    start_date: date
    end_date: date
    currency: Literal['USD'] = 'USD'
    budget_cents: int = Field(ge=1,le=5_000_000_000)
    constraints: list[ChannelConstraint] = Field(min_length=1,max_length=5)
    notes: str = Field(default='',max_length=1000)
    @model_validator(mode='after')
    def validate_flight(self):
        if self.end_date < self.start_date:
            raise ValueError('End date must be on or after start date')
        if (self.end_date - self.start_date).days > 365:
            raise ValueError('Flight length must be 366 days or fewer')
        return self

class PerformanceRow(BaseModel):
    model_config = ConfigDict(extra='forbid')
    date: date
    channel: Literal['search','social','ctv','display','audio']
    currency: Literal['USD'] = 'USD'
    spend_cents: int = Field(ge=0,le=5_000_000_000)
    impressions: int = Field(ge=0,le=10_000_000_000)
    clicks: int = Field(ge=0,le=10_000_000_000)
    conversions: int = Field(ge=0,le=10_000_000_000)
    revenue_cents: int = Field(default=0,ge=0,le=5_000_000_000)
    @model_validator(mode='after')
    def consistency(self):
        if self.clicks > self.impressions:
            raise ValueError('Clicks cannot exceed impressions')
        # conversions may be > clicks if view-through included; avoid invalid assumption
        return self

class PerformanceImport(BaseModel):
    model_config = ConfigDict(extra='forbid')
    rows: list[PerformanceRow] = Field(min_length=1,max_length=5000)
    source_label: str = Field(min_length=4,max_length=150)
    demo: bool = False

class Decision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    decision: Literal['approved','rejected']
    expected_revision: int = Field(ge=1)
    reason: str = Field(min_length=5,max_length=450)

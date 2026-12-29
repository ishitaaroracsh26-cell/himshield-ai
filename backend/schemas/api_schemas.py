"""Pydantic v2 request and response schemas for HimShield AI."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


RoleType = Literal["citizen", "moderator", "analyst", "admin"]
RiskCategory = Literal["LOW", "MODERATE", "HIGH", "VERY HIGH", "UNKNOWN"]
IncidentCategory = Literal[
    "landslide", "road_blockage", "rockfall", "flooding", "heavy_rainfall", "road_damage"
]
IncidentSeverity = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]
VerificationStatus = Literal["pending", "verified", "rejected", "resolved"]
ProvenanceType = Literal["OFFICIAL", "OBSERVED", "SUPPLEMENTARY", "MODEL_ESTIMATE", "DEMO"]


# --- Auth ---
class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    organization: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=30)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: RoleType
    organization: Optional[str] = None
    is_active: bool = True
    is_demo: bool = False
    last_login_at: Optional[str] = None
    created_at: Optional[str] = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class RoleUpdateRequest(BaseModel):
    role: RoleType
    is_active: Optional[bool] = None


# --- Incidents ---
class IncidentCreate(BaseModel):
    category: IncidentCategory
    severity: IncidentSeverity = "MODERATE"
    title: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=10, max_length=2000)
    district_id: Optional[str] = None
    road_segment_id: Optional[str] = None
    location_label: Optional[str] = Field(default=None, max_length=200)
    lat: float = Field(ge=30.0, le=33.8, description="Latitude within Himachal Pradesh bounds")
    lon: float = Field(ge=75.2, le=79.5, description="Longitude within Himachal Pradesh bounds")
    observed_at: str
    contact_preference: Literal["none", "email", "phone"] = "none"
    reporter_contact: Optional[str] = Field(default=None, max_length=120)

    @field_validator("title", "description")
    @classmethod
    def strip_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s


class IncidentModerationRequest(BaseModel):
    verification_status: VerificationStatus
    severity: Optional[IncidentSeverity] = None
    moderation_notes: Optional[str] = Field(default=None, max_length=1000)


# --- Copilot ---
class CopilotMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class CopilotChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=2000)
    district_id: Optional[str] = None
    road_segment_id: Optional[str] = None
    history: list[CopilotMessage] = Field(default_factory=list, max_length=10)


class CopilotCitation(BaseModel):
    label: str
    source: str
    provenance: str
    timestamp: Optional[str] = None
    url: Optional[str] = None


class CopilotChatResponse(BaseModel):
    answer: str
    model_used: str
    is_live_llm: bool
    citations: list[CopilotCitation]
    facts_summary: list[str]
    model_estimates_summary: list[str]
    safety_note: str
    demo_data_included: bool
    generated_at: str


# --- Admin ---
class DataSourceToggleRequest(BaseModel):
    is_enabled: bool
    notes: Optional[str] = Field(default=None, max_length=500)


class AlertRuleUpdateRequest(BaseModel):
    is_enabled: Optional[bool] = None
    email_notify: Optional[bool] = None
    severity_output: Optional[Literal["INFO", "LOW", "MODERATE", "HIGH", "CRITICAL"]] = None
    condition_json: Optional[dict[str, Any]] = None


class DemoModeUpdateRequest(BaseModel):
    enabled: bool
    banner: Optional[str] = Field(default=None, max_length=300)


class SyncRequest(BaseModel):
    source_ids: Optional[list[str]] = None
    include_live_open_meteo: bool = True


# --- Weather / Risk ---
class ContributingFactor(BaseModel):
    factor: str
    raw_value: str
    normalized_score: Optional[float] = None
    weight: float
    weighted_contribution: Optional[float] = None
    data_available: bool
    provenance: str
    source: str
    note: str

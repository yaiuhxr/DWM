"""Pydantic v2 request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    include_demo_dataset: bool = True


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    active_dataset_id: Optional[str] = None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: Optional[str] = None
    source_filename: Optional[str] = None
    is_synthetic: bool
    status: str
    row_count: int
    raw_row_count: int
    duplicate_count: int
    invalid_row_count: int
    unique_customers: int
    unique_orders: int
    unique_brands: int
    date_min: Optional[Any] = None
    date_max: Optional[Any] = None
    currency: str
    quality_report: Optional[Dict[str, Any]] = None
    data_version: int
    created_at: datetime


class DatasetRenameRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    description: Optional[str] = Field(default=None, max_length=1000)


class TrainMLRequest(BaseModel):
    dataset_id: Optional[str] = None
    k_mode: str = Field(default="auto", pattern="^(auto|manual)$")
    requested_k: Optional[int] = Field(default=None, ge=2, le=12)
    max_k: int = Field(default=8, ge=3, le=10)
    outlier_method: str = Field(default="winsorize_iqr", pattern="^(winsorize_iqr|log1p_iqr|clip_p99|none)$")
    random_state: int = Field(default=42, ge=0, le=99999)
    n_init: int = Field(default=20, ge=5, le=50)
    max_iter: int = Field(default=300, ge=50, le=1000)


class ReportCreateRequest(BaseModel):
    dataset_id: Optional[str] = None
    title: str = Field(default="RetailIQ Business Intelligence Report", min_length=3, max_length=220)
    subtitle: Optional[str] = Field(default=None, max_length=240)
    template_id: str = Field(default="comprehensive_bi")
    export_format: str = Field(default="pdf", pattern="^(pdf|xlsx|csv|png|svg)$")
    orientation: str = Field(default="portrait", pattern="^(portrait|landscape)$")
    theme: str = Field(default="navy_blue", pattern="^(navy_blue|emerald_slate|charcoal_minimal|royal_indigo)$")
    sections: List[str] = Field(default_factory=list)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    brands: List[str] = Field(default_factory=list)
    categories: List[str] = Field(default_factory=list)
    states: List[str] = Field(default_factory=list)
    segments: List[str] = Field(default_factory=list)
    chart_key: Optional[str] = None  # For PNG/SVG single-chart exports
    logo_id: Optional[str] = None
    prepared_by: Optional[str] = Field(default="RetailIQ Analytics", max_length=120)

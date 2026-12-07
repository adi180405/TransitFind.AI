from pydantic import BaseModel, field_validator
from typing import Optional, List

class UserRegister(BaseModel):
    full_name: str
    email: str
    phone: str = ""
    password: str

    @field_validator("email")
    @classmethod
    def _valid_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return v

    @field_validator("password")
    @classmethod
    def _valid_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters.")
        return v

    @field_validator("full_name")
    @classmethod
    def _valid_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Full name is required.")
        return v

class UserLogin(BaseModel):
    email: str
    password: str
    portal: str = "user"  # "user" or "admin"

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

class ItemOut(BaseModel):
    id: str
    report_type: str
    name: str
    category: str
    cnn_predicted_label: Optional[str] = None
    detected_color: Optional[str] = None
    color: Optional[str] = None
    brand: Optional[str] = None
    details: Optional[str] = None
    mode: str
    station: str
    date: str
    time: str
    image: Optional[str] = None
    is_approved: bool
    status: str
    route_number: Optional[str] = None
    created_at: Optional[str] = None
    # Private fields: only filled in for admins, never on public endpoints.
    reporter_name: Optional[str] = None
    reporter_email: Optional[str] = None
    reporter_phone: Optional[str] = None
    match: int = 85

class ClaimCreate(BaseModel):
    item_id: str
    claimant_name: str
    claimant_phone: str
    identifying_detail: str

class ClaimOut(BaseModel):
    claim_id: int
    item_id: str
    status: str
    message: str

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"

class ChatResponse(BaseModel):
    reply: str
    matched_items: List[dict] = []

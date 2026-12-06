from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from app.database import Base

class UserAccount(Base):
    __tablename__ = "user_accounts"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    phone = Column(String(30), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="user", index=True)  # "user" or "admin"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class ItemReport(Base):
    __tablename__ = "item_reports"

    id = Column(Integer, primary_key=True, index=True)
    ref_code = Column(String(20), unique=True, index=True)       # e.g., TF-1042
    report_type = Column(String(10), index=True)                 # "Lost" (Reported) or "Found" (Received)
    name = Column(String(120), nullable=False)
    category = Column(String(50), index=True)
    cnn_predicted_label = Column(String(80), nullable=True)
    detected_color = Column(String(30), nullable=True)
    color = Column(String(30), index=True)
    brand = Column(String(60), nullable=True)
    details = Column(Text, nullable=True)
    mode = Column(String(30), index=True)
    station = Column(String(80), index=True)
    incident_date = Column(String(20))
    incident_time = Column(String(20))
    route_number = Column(String(50), nullable=True)
    reporter_name = Column(String(100))
    reporter_phone = Column(String(30))
    reporter_email = Column(String(100))
    image_url = Column(String(255), nullable=True)
    is_approved = Column(Boolean, default=False, index=True)     # False until Admin approves!
    status = Column(String(25), default="Pending Approval")      # Pending Approval, Approved, Matched, Returned, Rejected
    created_at = Column(DateTime, default=datetime.utcnow)

class ClaimRequest(Base):
    __tablename__ = "claim_requests"

    id = Column(Integer, primary_key=True, index=True)
    item_ref_code = Column(String(20), index=True)
    claimant_name = Column(String(100), nullable=False)
    claimant_phone = Column(String(30), nullable=False)
    identifying_detail = Column(Text, nullable=False)
    verification_status = Column(String(25), default="Under Review")
    created_at = Column(DateTime, default=datetime.utcnow)

class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(40), index=True)
    actor = Column(String(120))
    message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

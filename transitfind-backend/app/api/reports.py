import io
import os
import uuid
from PIL import Image
from typing import Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import ItemReport, ActivityLog, UserAccount
from app.security import get_current_user
from app.schemas import ItemOut
from app.config import settings
from app.ml.cnn_encoder import cnn_extractor
from app.ml.text_matcher import parse_lost_description
from app.ml.vector_store import vector_store
from app.realtime import live_manager

router = APIRouter(prefix="/api/reports", tags=["Reports"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

def _generate_ref_code(db: Session) -> str:
    highest = 1000
    for (code,) in db.query(ItemReport.ref_code).all():
        try:
            highest = max(highest, int(str(code).split("-")[-1]))
        except ValueError:
            continue
    return f"TF-{highest + 1}"

def to_item_out(item: ItemReport, match_score: int = 88, include_private: bool = False) -> ItemOut:
    return ItemOut(
        id=item.ref_code,
        report_type=item.report_type,
        name=item.name,
        category=item.category,
        cnn_predicted_label=item.cnn_predicted_label,
        detected_color=item.detected_color,
        color=item.color,
        brand=item.brand,
        details=item.details,
        mode=item.mode,
        station=item.station,
        date=item.incident_date,
        time=item.incident_time,
        image=item.image_url,
        is_approved=item.is_approved,
        status=item.status,
        route_number=item.route_number or None,
        created_at=item.created_at.strftime("%Y-%m-%d %H:%M") if item.created_at else None,
        reporter_name=item.reporter_name if include_private else None,
        reporter_email=item.reporter_email if include_private else None,
        reporter_phone=item.reporter_phone if include_private else None,
        match=match_score
    )

@router.post("/", response_model=ItemOut)
async def create_report(
    report_type: str = Form(...),
    name: str = Form(...),
    category: str = Form("Auto"),
    color: str = Form("Unknown"),
    brand: str = Form(""),
    details: str = Form(""),
    mode: str = Form("Suburban"),
    station: str = Form(...),
    incident_date: str = Form(...),
    incident_time: str = Form("12:00"),
    route_number: str = Form(""),
    reporter_name: str = Form(...),
    reporter_phone: str = Form(...),
    reporter_email: str = Form(...),
    photo: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db)
):
    report_type = report_type.strip().capitalize()
    if report_type not in ("Lost", "Found"):
        raise HTTPException(status_code=400, detail="Report type must be Lost or Found.")
    has_photo = photo is not None and bool(photo.filename)
    if report_type == "Found" and not has_photo:
        raise HTTPException(status_code=400, detail="Found item reports require an uploaded photo for CNN indexing.")

    ref_code = _generate_ref_code(db)
    image_url = None
    cnn_label = None
    detected_color = None

    if has_photo:
        image_bytes = await photo.read()
        if len(image_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="Photo is larger than 5 MB.")
        try:
            Image.open(io.BytesIO(image_bytes)).verify()
        except Exception:
            raise HTTPException(status_code=400, detail="The uploaded file is not a valid image (use JPG or PNG).")
        ext = os.path.splitext(photo.filename or "upload.jpg")[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            ext = ".jpg"
        filename = f"{ref_code}_{uuid.uuid4().hex[:6]}{ext}"
        save_path = os.path.join(settings.UPLOAD_DIR, filename)
        with open(save_path, "wb") as f:
            f.write(image_bytes)
        image_url = f"/uploads/{filename}"  # relative; the frontend adds the server address

        cnn_result = cnn_extractor.analyze_image(image_bytes)
        cnn_label = cnn_result["predicted_label"]
        detected_color = cnn_result["detected_color"]

        if not category or category == "Auto":
            category = cnn_result["mapped_category"]
        if not color or color == "Unknown":
            color = detected_color

        vector_store.upsert_item_embedding(
            ref_code=ref_code,
            embedding=cnn_result["embedding"],
            metadata={"report_type": report_type, "category": category, "color": color, "station": station}
        )

    # No photo (typical for Lost reports): infer category / colour from the text instead of storing "Auto".
    if not category or category == "Auto":
        parsed = parse_lost_description(f"{name} {details}")
        category = parsed["category"] or "Accessories"
    if not color or color == "Unknown":
        parsed_color = parse_lost_description(f"{name} {details}")["color"]
        color = parsed_color or "Unknown"

    db_item = ItemReport(
        ref_code=ref_code,
        report_type=report_type,
        name=name,
        category=category,
        cnn_predicted_label=cnn_label,
        detected_color=detected_color,
        color=color,
        brand=brand,
        details=details,
        mode=mode,
        station=station,
        incident_date=incident_date,
        incident_time=incident_time,
        route_number=route_number,
        reporter_name=reporter_name,
        reporter_phone=reporter_phone,
        reporter_email=reporter_email,
        image_url=image_url,
        is_approved=False,
        status="Pending Approval"
    )
    log_msg = f"New {report_type} report #{ref_code} ({name}) at {station} submitted — awaiting Admin Approval"
    db.add(db_item)
    db.add(ActivityLog(event_type="REPORT_SUBMITTED", actor=reporter_email, message=log_msg))
    db.commit()
    db.refresh(db_item)

    await live_manager.broadcast("REPORT_SUBMITTED", reporter_email, log_msg, {"ref_code": ref_code})
    return to_item_out(db_item, match_score=95)

@router.get("/", response_model=list[ItemOut])
def list_approved_public_reports(
    report_type: Optional[str] = None,
    category: Optional[str] = None,
    mode: Optional[str] = None,
    station: Optional[str] = None,
    color: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(ItemReport).filter(ItemReport.is_approved == True)
    if report_type:
        query = query.filter(ItemReport.report_type == report_type)
    if category:
        query = query.filter(ItemReport.category == category)
    if mode:
        query = query.filter(ItemReport.mode == mode)
    if station:
        query = query.filter(ItemReport.station == station)
    if color:
        query = query.filter(ItemReport.color == color)

    items = query.order_by(ItemReport.created_at.desc()).all()
    return [to_item_out(i, match_score=90) for i in items]

@router.get("/mine", response_model=list[ItemOut])
def list_my_reports(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Reports submitted with the signed-in user's email, including pending and rejected ones."""
    email = (current_user.email or "").strip().lower()
    items = (
        db.query(ItemReport)
        .filter(ItemReport.reporter_email.ilike(email))
        .order_by(ItemReport.created_at.desc())
        .all()
    )
    return [to_item_out(i, match_score=0, include_private=True) for i in items]


@router.get("/{ref_code}", response_model=ItemOut)
def get_report_details(ref_code: str, db: Session = Depends(get_db)):
    item = db.query(ItemReport).filter(ItemReport.ref_code == ref_code.upper(), ItemReport.is_approved == True).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found or awaiting admin approval.")
    return to_item_out(item, match_score=94)

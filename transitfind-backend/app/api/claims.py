from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import ItemReport, ClaimRequest, ActivityLog
from app.schemas import ClaimCreate, ClaimOut
from app.realtime import live_manager

router = APIRouter(prefix="/api/claims", tags=["Claims"])

@router.post("/", response_model=ClaimOut)
async def submit_claim(payload: ClaimCreate, db: Session = Depends(get_db)):
    item = db.query(ItemReport).filter(
        ItemReport.ref_code == payload.item_id.upper(),
        ItemReport.is_approved == True
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Approved item report not found.")
    if item.status == "Returned":
        raise HTTPException(status_code=400, detail="This item has already been returned to its owner.")

    claim = ClaimRequest(
        item_ref_code=item.ref_code,
        claimant_name=payload.claimant_name,
        claimant_phone=payload.claimant_phone,
        identifying_detail=payload.identifying_detail
    )
    item.status = "Matched"
    msg = f"Ownership claim submitted for #{item.ref_code} ({item.name}) by {payload.claimant_name}"
    db.add(claim)
    db.add(ActivityLog(event_type="CLAIM_SUBMITTED", actor=payload.claimant_name, message=msg))
    db.commit()
    db.refresh(claim)

    await live_manager.broadcast("CLAIM_SUBMITTED", payload.claimant_name, msg, {"ref_code": item.ref_code})

    return ClaimOut(
        claim_id=claim.id,
        item_id=claim.item_ref_code,
        status=claim.verification_status,
        message="Secure claim logged. Admin will verify your hidden detail before release."
    )

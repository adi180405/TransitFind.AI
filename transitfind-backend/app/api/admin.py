from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import UserAccount, ItemReport, ClaimRequest, ActivityLog
from app.security import require_admin
from app.api.reports import to_item_out
from app.realtime import live_manager

router = APIRouter(prefix="/api/admin", tags=["Admin Dashboard"])

@router.get("/overview")
def get_admin_overview(
    admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db)
):
    pending_approval = db.query(ItemReport).filter(ItemReport.is_approved == False, ItemReport.status != "Rejected").count()
    approved_live = db.query(ItemReport).filter(ItemReport.is_approved == True).count()
    received_found = db.query(ItemReport).filter(ItemReport.report_type == "Found").count()
    reported_lost = db.query(ItemReport).filter(ItemReport.report_type == "Lost").count()
    matched_claims = db.query(ItemReport).filter(ItemReport.status == "Matched").count()
    returned_count = db.query(ItemReport).filter(ItemReport.status == "Returned").count()
    total_users = db.query(UserAccount).count()

    logs = db.query(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(30).all()
    users = db.query(UserAccount).order_by(UserAccount.created_at.desc()).all()
    claims = db.query(ClaimRequest).order_by(ClaimRequest.created_at.desc()).all()
    item_lookup = db.query(ItemReport).filter(ItemReport.ref_code.in_([c.item_ref_code for c in claims])).all() if claims else []

    return {
        "kpis": {
            "pending_approval": pending_approval,
            "approved_live": approved_live,
            "received_found": received_found,
            "reported_lost": reported_lost,
            "matched_claims": matched_claims,
            "returned_count": returned_count,
            "total_users": total_users,
        },
        "logs": [
            {
                "id": l.id,
                "event_type": l.event_type,
                "actor": l.actor,
                "message": l.message,
                "timestamp": l.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
            }
            for l in logs
        ],
        "users": [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "role": u.role,
                "created_at": u.created_at.strftime("%Y-%m-%d %H:%M")
            }
            for u in users
        ],
        "claims": [
            {
                "id": c.id,
                "item_ref_code": c.item_ref_code,
                "item_name": next((i.name for i in item_lookup if i.ref_code == c.item_ref_code), ""),
                "claimant_name": c.claimant_name,
                "claimant_phone": c.claimant_phone,
                "identifying_detail": c.identifying_detail,
                "verification_status": c.verification_status,
                "created_at": c.created_at.strftime("%Y-%m-%d %H:%M")
            }
            for c in claims
        ]
    }

@router.get("/items")
def get_all_admin_items(
    admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db)
):
    items = db.query(ItemReport).order_by(ItemReport.created_at.desc()).all()
    return [to_item_out(i, match_score=92, include_private=True) for i in items]

@router.post("/items/{ref_code}/approve")
async def approve_item(
    ref_code: str,
    admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db)
):
    item = db.query(ItemReport).filter(ItemReport.ref_code == ref_code.upper()).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item report not found.")

    item.is_approved = True
    item.status = "Approved"
    msg = f"Admin {admin.full_name} APPROVED #{item.ref_code} ({item.name}) — now live on public website"
    db.add(ActivityLog(event_type="ITEM_APPROVED", actor=admin.email, message=msg))
    db.commit()

    await live_manager.broadcast("ITEM_APPROVED", admin.email, msg, {"ref_code": item.ref_code})
    return {"id": item.ref_code, "is_approved": True, "status": item.status}

@router.post("/items/{ref_code}/reject")
async def reject_item(
    ref_code: str,
    admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db)
):
    item = db.query(ItemReport).filter(ItemReport.ref_code == ref_code.upper()).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item report not found.")

    item.is_approved = False
    item.status = "Rejected"
    msg = f"Admin {admin.full_name} REJECTED #{item.ref_code} ({item.name}) — hidden from public website"
    db.add(ActivityLog(event_type="ITEM_REJECTED", actor=admin.email, message=msg))
    db.commit()

    await live_manager.broadcast("ITEM_REJECTED", admin.email, msg, {"ref_code": item.ref_code})
    return {"id": item.ref_code, "is_approved": False, "status": item.status}

@router.post("/items/{ref_code}/return")
async def mark_item_returned(
    ref_code: str,
    admin: UserAccount = Depends(require_admin),
    db: Session = Depends(get_db)
):
    item = db.query(ItemReport).filter(ItemReport.ref_code == ref_code.upper()).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item report not found.")

    item.is_approved = True
    item.status = "Returned"
    msg = f"Admin {admin.full_name} marked #{item.ref_code} ({item.name}) as RETURNED to owner"
    db.add(ActivityLog(event_type="ITEM_RETURNED", actor=admin.email, message=msg))
    db.commit()

    await live_manager.broadcast("ITEM_RETURNED", admin.email, msg, {"ref_code": item.ref_code})
    return {"id": item.ref_code, "status": item.status}


async def _resolve_claim(claim_id: int, verdict: str, admin: UserAccount, db: Session):
    claim = db.query(ClaimRequest).filter(ClaimRequest.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found.")
    claim.verification_status = verdict
    item = db.query(ItemReport).filter(ItemReport.ref_code == claim.item_ref_code).first()
    if item and verdict == "Rejected" and item.status == "Matched":
        # No other open claim left on this item? Put it back on the board.
        others = db.query(ClaimRequest).filter(
            ClaimRequest.item_ref_code == claim.item_ref_code,
            ClaimRequest.id != claim.id,
            ClaimRequest.verification_status.in_(["Under Review", "Verified"]),
        ).count()
        if others == 0:
            item.status = "Approved"
    msg = f"Admin {admin.full_name} {verdict.upper()} the claim by {claim.claimant_name} on #{claim.item_ref_code}"
    db.add(ActivityLog(event_type=f"CLAIM_{verdict.upper()}", actor=admin.email, message=msg))
    db.commit()
    await live_manager.broadcast(f"CLAIM_{verdict.upper()}", admin.email, msg, {"ref_code": claim.item_ref_code})
    return {"id": claim.id, "item_id": claim.item_ref_code, "status": claim.verification_status}

@router.post("/claims/{claim_id}/verify")
async def verify_claim(claim_id: int, admin: UserAccount = Depends(require_admin), db: Session = Depends(get_db)):
    return await _resolve_claim(claim_id, "Verified", admin, db)

@router.post("/claims/{claim_id}/reject")
async def reject_claim(claim_id: int, admin: UserAccount = Depends(require_admin), db: Session = Depends(get_db)):
    return await _resolve_claim(claim_id, "Rejected", admin, db)

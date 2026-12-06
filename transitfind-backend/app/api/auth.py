from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import UserAccount, ActivityLog
from app.schemas import UserRegister, UserLogin, TokenOut
from app.security import hash_password, verify_password, create_access_token, get_current_user
from app.realtime import live_manager

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/register", response_model=TokenOut)
async def register_user(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(UserAccount).filter(UserAccount.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    user = UserAccount(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role="user"
    )
    db.add(user)
    db.add(ActivityLog(event_type="USER_REGISTER", actor=user.email, message=f"New passenger registered: {user.full_name}"))
    db.commit()
    db.refresh(user)

    await live_manager.broadcast("USER_REGISTER", user.email, f"New passenger account created: {user.full_name}")

    token = create_access_token({"sub": user.email, "role": user.role, "name": user.full_name})
    return TokenOut(
        access_token=token,
        user={"id": user.id, "full_name": user.full_name, "email": user.email, "phone": user.phone, "role": user.role}
    )

@router.post("/login", response_model=TokenOut)
async def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(UserAccount).filter(UserAccount.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        await live_manager.broadcast("AUTH_FAILED", payload.email, f"Failed {payload.portal} login attempt for {payload.email}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if payload.portal == "admin" and user.role != "admin":
        await live_manager.broadcast("UNAUTHORIZED_ADMIN", user.email, f"Blocked non-admin user {user.email} from Admin Portal")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: This account does not have Admin privileges.")

    event_type = "ADMIN_LOGIN" if user.role == "admin" else "USER_LOGIN"
    msg = f"{'Admin' if user.role == 'admin' else 'Passenger'} signed in: {user.full_name} ({user.email})"
    db.add(ActivityLog(event_type=event_type, actor=user.email, message=msg))
    db.commit()

    await live_manager.broadcast(event_type, user.email, msg)

    token = create_access_token({"sub": user.email, "role": user.role, "name": user.full_name})
    return TokenOut(
        access_token=token,
        user={"id": user.id, "full_name": user.full_name, "email": user.email, "phone": user.phone, "role": user.role}
    )

@router.get("/me")
def get_me(current_user: UserAccount = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone,
        "role": current_user.role
    }

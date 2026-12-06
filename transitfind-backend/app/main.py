import os
from contextlib import asynccontextmanager
from datetime import date, timedelta
import jwt
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.database import Base, engine, SessionLocal
from app.models import UserAccount, ItemReport, ActivityLog
from app.security import hash_password
from app.realtime import live_manager
from app.api import auth, reports, search, claims, admin, chat

def _seed_initial_data():
    db = SessionLocal()
    try:
        if db.query(UserAccount).count() == 0:
            admin_user = UserAccount(
                full_name="TransitFind Chief Admin",
                email="admin@transitfind.ai",
                phone="+91 98200 00001",
                password_hash=hash_password("Admin@123"),
                role="admin"
            )
            demo_user = UserAccount(
                full_name="Aditya Kadam",
                email="passenger@transitfind.ai",
                phone="+91 73874 35629",
                password_hash=hash_password("User@123"),
                role="user"
            )
            db.add_all([admin_user, demo_user])
            db.add(ActivityLog(event_type="SYSTEM_BOOT", actor="system", message="Default Admin & Passenger accounts initialized."))

        if db.query(ItemReport).count() == 0:
            today = date.today()

            def d(days_ago: int) -> str:
                return (today - timedelta(days=days_ago)).isoformat()

            U = "https://images.unsplash.com/"
            demo_items = [
                ItemReport(ref_code="TF-1042", report_type="Found", name="Black Backpack", category="Bags",
                           cnn_predicted_label="backpack", detected_color="Black", color="Black", brand="Skybags",
                           details="Small side pocket, red keychain tag, slightly worn bottom.",
                           mode="Suburban", station="CSMT Bus Stand", incident_date=d(1), incident_time="10:24",
                           reporter_name="Station Desk CSMT", reporter_phone="+91 98200 11223",
                           reporter_email="csmt@transitfind.ai",
                           image_url=U + "photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=800&q=80",
                           is_approved=True, status="Approved"),
                ItemReport(ref_code="TF-1041", report_type="Found", name="Laptop Bag (Silver)", category="Bags",
                           cnn_predicted_label="briefcase", detected_color="Silver", color="Silver", brand="Dell",
                           details="Padded sleeve with wireless mouse inside front zip.",
                           mode="Metro", station="Pune Station", incident_date=d(2), incident_time="16:15",
                           reporter_name="Pune Metro Desk", reporter_phone="+91 98200 44556",
                           reporter_email="pune@transitfind.ai",
                           image_url=U + "photo-1622560480605-d83c853bc5c3?auto=format&fit=crop&w=800&q=80",
                           is_approved=True, status="Approved"),
                ItemReport(ref_code="TF-1040", report_type="Found", name="Blue Umbrella", category="Accessories",
                           cnn_predicted_label="umbrella", detected_color="Blue", color="Blue", brand="",
                           details="Folding umbrella with wooden handle.",
                           mode="Bus", station="Dadar Station", incident_date=d(3), incident_time="08:40",
                           reporter_name="Dadar Bus Depot", reporter_phone="+91 98200 77889",
                           reporter_email="dadar@transitfind.ai",
                           image_url=U + "photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=800&q=80",
                           is_approved=True, status="Approved"),
                ItemReport(ref_code="TF-1039", report_type="Found", name="Wireless Earbuds", category="Electronics",
                           cnn_predicted_label="ipod", detected_color="White", color="White", brand="Sony",
                           details="White charging case with a small scratch on the lid.",
                           mode="Metro", station="Andheri Station", incident_date=d(4), incident_time="19:05",
                           reporter_name="Andheri Metro Desk", reporter_phone="+91 98200 33445",
                           reporter_email="andheri@transitfind.ai",
                           image_url=U + "photo-1590658268037-6bf12165a8df?auto=format&fit=crop&w=800&q=80",
                           is_approved=True, status="Approved"),
                ItemReport(ref_code="TF-1038", report_type="Found", name="Water Bottle", category="Bottles",
                           cnn_predicted_label="water bottle", detected_color="Blue", color="Blue", brand="Milton",
                           details="Steel bottle with a dented base and a sticker on the side.",
                           mode="Suburban", station="Andheri Station", incident_date=d(5), incident_time="07:50",
                           reporter_name="Andheri Station Desk", reporter_phone="+91 98200 33446",
                           reporter_email="andheri@transitfind.ai",
                           image_url=U + "photo-1602143407151-7111542de6e8?auto=format&fit=crop&w=800&q=80",
                           is_approved=True, status="Approved"),
                ItemReport(ref_code="TF-1037", report_type="Found", name="Tote Bag", category="Bags",
                           cnn_predicted_label="purse", detected_color="Black", color="Black", brand="",
                           details="Canvas tote with a book and a pair of reading glasses inside.",
                           mode="Suburban", station="Thane Station", incident_date=d(6), incident_time="21:10",
                           reporter_name="Thane Station Desk", reporter_phone="+91 98200 55667",
                           reporter_email="thane@transitfind.ai",
                           image_url=U + "photo-1544816155-12df9643f363?auto=format&fit=crop&w=800&q=80",
                           is_approved=True, status="Approved"),
                ItemReport(ref_code="TF-1043", report_type="Lost", name="Wireless Earbuds Case (White)",
                           category="Electronics", cnn_predicted_label="ipod", detected_color="White", color="White",
                           brand="Sony", details="Left on seat 14 near Dadar platform 2.",
                           mode="Suburban", station="Dadar Station", incident_date=d(0), incident_time="09:10",
                           reporter_name="Aditya Kadam", reporter_phone="+91 73874 35629",
                           reporter_email="passenger@transitfind.ai",
                           image_url=U + "photo-1606220588913-b3aacb4d2f46?auto=format&fit=crop&w=800&q=80",
                           is_approved=False, status="Pending Approval"),
            ]
            db.add_all(demo_items)
        db.commit()
    finally:
        db.close()

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    _seed_initial_data()
    yield

app = FastAPI(
    title="TransitFind AI Backend (Secure Auth + Admin Approval + Live Monitor)",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

app.include_router(auth.router)
app.include_router(reports.router)
app.include_router(search.router)
app.include_router(claims.router)
app.include_router(admin.router)
app.include_router(chat.router)

def _ws_user_is_admin(token: str) -> bool:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return False
    db = SessionLocal()
    try:
        user = db.query(UserAccount).filter(UserAccount.email == payload.get("sub")).first()
        return bool(user and user.is_active and user.role == "admin")
    finally:
        db.close()


@app.websocket("/ws/admin/live")
async def websocket_admin_live(websocket: WebSocket, token: str = ""):
    # Only signed-in admins may watch the live audit feed (it contains emails and actions).
    if not token or not _ws_user_is_admin(token):
        await websocket.close(code=4401)
        return
    await live_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        live_manager.disconnect(websocket)

@app.get("/api/health")
def health_check():
    return {"status": "online", "service": "TransitFind AI Backend v2"}


# Serve the website from the same server, so opening http://localhost:8000 is all you need.
_backend_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_frontend_dir = os.environ.get("FRONTEND_DIR") or os.path.abspath(
    os.path.join(_backend_root, settings.FRONTEND_DIR)
)
if os.path.isdir(_frontend_dir):
    app.mount("/", StaticFiles(directory=_frontend_dir, html=True), name="frontend")

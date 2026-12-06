# TransitFind AI — Full-Stack Secure Auth, Admin Approval & Real-Time Monitoring

## Quick Start

1. **Backend (FastAPI + ResNet50 CNN + WebSockets):**
   ```bash
   cd transitfind-backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```

2. **Frontend:**
   Open `transitfind-frontend/index.html` (or serve via Live Server / `python -m http.server 5500`).

3. **Demo Accounts:**
   - **Admin Portal (`login.html` -> Admin Login):** `admin@transitfind.ai` / `Admin@123`
   - **Passenger Login (`login.html` -> Passenger Login):** `passenger@transitfind.ai` / `User@123`

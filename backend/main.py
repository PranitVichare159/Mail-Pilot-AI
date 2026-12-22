from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request

from config import get_settings
from auth.authentication import hash_password
from routes.auth_routes import router as auth_router
from routes.admin_routes import router as admin_router
from routes.email_account_routes import router as email_account_router
from routes.email_account_routes import set_monitor_manager as set_account_monitor_manager
from routes.monitor_routes import router as monitor_router, set_monitor_manager
from routes.email_routes import router as email_router
from routes.ai_routes import router as ai_router
from routes.reply_routes import router as reply_router
from routes.dashboard_routes import router as dashboard_router
from routes.notification_routes import router as notification_router
from email_service.imap_monitor import ImapMonitorManager
from storage.json_storage import read_json, write_json


settings = get_settings()
monitor_manager = ImapMonitorManager(poll_interval_seconds=30)
set_monitor_manager(monitor_manager)
set_account_monitor_manager(monitor_manager)
app = FastAPI(
    title="MailPilot AI",
    description="Local AI-powered email automation with human approval",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        settings.frontend_origin,
    ],
    allow_origin_regex=r"^http://(?:localhost|127\.0\.0\.1|(?:10|192\.168|172\.(?:1[6-9]|2[0-9]|3[0-1]))(?:\.[0-9]{1,3}){1,3})(:5173)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.on_event("startup")
def initialize_storage() -> None:
    for filename in (
        "users.json",
        "admins.json",
        "email_accounts.json",
        "email_history.json",
        "generated_replies.json",
        "activity_logs.json",
    ):
        read_json(filename, [])

    # Normalize existing Gmail accounts. Gmail IMAP/SMTP username must be the
    # full email address, not the display name or application username.
    accounts = read_json("email_accounts.json", [])
    accounts_changed = False
    for account in accounts:
        if str(account.get("provider", "")).strip().lower() == "gmail":
            email_address = str(account.get("email_address", "")).strip().lower()
            if email_address and account.get("username") != email_address:
                account["username"] = email_address
                accounts_changed = True
    if accounts_changed:
        write_json("email_accounts.json", accounts)

    admins = read_json("admins.json", [])
    if not admins:
        import uuid
        write_json("admins.json", [{
            "id": str(uuid.uuid4()),
            "username": settings.admin_username,
            "full_name": "System Administrator",
            "password_hash": hash_password(settings.admin_password),
            "active": True,
            "created_at": "system-bootstrap",
        }])

    monitor_manager.start_all()


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(email_account_router)
app.include_router(monitor_router)
app.include_router(email_router)
app.include_router(ai_router)
app.include_router(reply_router)
app.include_router(dashboard_router)
app.include_router(notification_router)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "healthy",
        "app": settings.app_name,
        "database": "none",
        "storage": "local-json",
    }




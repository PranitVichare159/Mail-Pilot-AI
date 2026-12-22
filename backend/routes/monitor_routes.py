from fastapi import APIRouter, HTTPException, Request

from auth.authorization import require_role
from email_service.imap_monitor import ImapMonitorManager


router = APIRouter(prefix="/api/admin/monitoring", tags=["email monitoring"])
monitor_manager: ImapMonitorManager | None = None


def set_monitor_manager(manager: ImapMonitorManager) -> None:
    global monitor_manager
    monitor_manager = manager


@router.get("/status")
def monitoring_status(request: Request) -> dict:
    require_role(request, "admin")
    if monitor_manager is None:
        return {"workers": {}}
    return {"workers": monitor_manager.status()}


@router.post("/{account_id}/start")
def start_monitoring(account_id: str, request: Request) -> dict:
    require_role(request, "admin")
    if monitor_manager is None:
        raise HTTPException(status_code=503, detail="Monitoring service is unavailable")
    from storage.json_storage import read_json
    account = next((item for item in read_json("email_accounts.json", []) if item["id"] == account_id), None)
    if account is None:
        raise HTTPException(status_code=404, detail="Email account not found")
    started = monitor_manager.start(account_id)
    return {"started": started, "account_id": account_id}


@router.post("/{account_id}/stop")
def stop_monitoring(account_id: str, request: Request) -> dict:
    require_role(request, "admin")
    if monitor_manager is None:
        raise HTTPException(status_code=503, detail="Monitoring service is unavailable")
    stopped = monitor_manager.stop(account_id)
    return {"stopped": stopped, "account_id": account_id}


@router.post("/{account_id}/restart")
def restart_monitoring(account_id: str, request: Request) -> dict:
    require_role(request, "admin")
    if monitor_manager is None:
        raise HTTPException(status_code=503, detail="Monitoring service is unavailable")
    restarted = monitor_manager.restart(account_id)
    return {"restarted": restarted, "account_id": account_id}

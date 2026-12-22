from fastapi import HTTPException, Request, status

from auth.authentication import get_session


def require_role(request: Request, role: str) -> dict:
    session = get_session(request)
    if session["role"] != role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    return session

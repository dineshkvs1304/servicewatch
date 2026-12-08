from fastapi import HTTPException, Request

from app.core.security import Principal


def get_current_principal(request: Request) -> Principal:
    principal = getattr(
        request.state,
        "principal",
        None,
    )

    if not isinstance(principal, Principal):
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )

    return principal


def require_operator(request: Request) -> Principal:
    principal = get_current_principal(request)

    if principal.role != "operator":
        raise HTTPException(
            status_code=403,
            detail="Operator access required",
        )

    return principal

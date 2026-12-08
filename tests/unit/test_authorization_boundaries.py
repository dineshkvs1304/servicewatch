import pytest
from fastapi import HTTPException, Request

from app.core.authorization import (
    get_current_principal,
    require_operator,
)
from app.core.security import Principal


def make_request() -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
        }
    )


def test_missing_principal_rejected() -> None:
    request = make_request()

    with pytest.raises(HTTPException) as error:
        get_current_principal(request)

    assert error.value.status_code == 401


def test_invalid_principal_rejected() -> None:
    request = make_request()

    request.state.principal = {
        "username": "operator",
        "role": "operator",
    }

    with pytest.raises(HTTPException) as error:
        get_current_principal(request)

    assert error.value.status_code == 401


def test_authenticated_principal_returned() -> None:
    request = make_request()

    principal = Principal(
        username="viewer",
        role="viewer",
    )

    request.state.principal = principal

    assert get_current_principal(request) == principal


def test_viewer_operator_access_rejected() -> None:
    request = make_request()

    request.state.principal = Principal(
        username="viewer",
        role="viewer",
    )

    with pytest.raises(HTTPException) as error:
        require_operator(request)

    assert error.value.status_code == 403


def test_operator_access_granted() -> None:
    request = make_request()

    principal = Principal(
        username="operator",
        role="operator",
    )

    request.state.principal = principal

    assert require_operator(request) == principal


def test_missing_operator_principal_rejected() -> None:
    request = make_request()

    with pytest.raises(HTTPException) as error:
        require_operator(request)

    assert error.value.status_code == 401

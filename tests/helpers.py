"""Builders for specification objects used in the tests."""

from __future__ import annotations

import json
from pathlib import Path

from gatewayaudit.spec import Backend, Deployment, Policies, Route

FUNCTION = "ocid1.fnfunc.oc1.ap-mumbai-1.example"


def route(path="/v1/orders", methods=("GET",), backend=None, auth=None) -> Route:
    return Route(
        path=path,
        methods=tuple(methods),
        backend=backend or Backend(type="ORACLE_FUNCTIONS_BACKEND", function_id=FUNCTION),
        authorization_type=auth,
    )


def deployment(routes=None, policies=None) -> Deployment:
    return Deployment(
        display_name="orders-api",
        path_prefix="/v1",
        routes=list(routes) if routes is not None else [route()],
        policies=policies
        or Policies(
            authentication_type="JWT_AUTHENTICATION",
            cors_origins=("https://shop.example.com",),
            rate_limit_per_second=50.0,
        ),
    )


def write_spec(path: Path, payload: dict) -> Path:
    path.write_text(json.dumps(payload))
    return path

"""Reading and validating a deployment specification."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
KNOWN_BACKENDS = {"ORACLE_FUNCTIONS_BACKEND", "HTTP_BACKEND", "STOCK_RESPONSE_BACKEND"}


class SpecError(ValueError):
    """The specification is missing a required part or is malformed."""


@dataclass(frozen=True)
class Backend:
    type: str
    url: str | None = None
    function_id: str | None = None
    connect_timeout_in_seconds: int | None = None


@dataclass(frozen=True)
class Route:
    path: str
    methods: tuple[str, ...]
    backend: Backend
    authorization_type: str | None = None

    @property
    def is_mutating(self) -> bool:
        return any(method in MUTATING_METHODS for method in self.methods)


@dataclass(frozen=True)
class Policies:
    authentication_type: str | None = None
    anonymous_access_allowed: bool = False
    cors_origins: tuple[str, ...] = ()
    rate_limit_per_second: float | None = None


@dataclass
class Deployment:
    display_name: str
    path_prefix: str
    routes: list[Route] = field(default_factory=list)
    policies: Policies = field(default_factory=Policies)


def _backend(raw: dict) -> Backend:
    if not isinstance(raw, dict):
        raise SpecError("a route backend must be an object")
    backend_type = raw.get("type")
    if not isinstance(backend_type, str) or not backend_type:
        raise SpecError("a route backend needs a type")
    timeout = raw.get("connectTimeoutInSeconds")
    if timeout is not None and not isinstance(timeout, (int, float)):
        raise SpecError("connectTimeoutInSeconds must be a number")
    return Backend(
        type=backend_type,
        url=raw.get("url"),
        function_id=raw.get("functionId"),
        connect_timeout_in_seconds=int(timeout) if timeout is not None else None,
    )


def _route(raw: dict, index: int) -> Route:
    if not isinstance(raw, dict):
        raise SpecError(f"route {index} is not an object")
    path = raw.get("path")
    if not isinstance(path, str) or not path:
        raise SpecError(f"route {index} needs a path")
    methods = raw.get("methods")
    if not isinstance(methods, list) or not all(isinstance(m, str) for m in methods):
        raise SpecError(f"route {path} needs a methods list")
    authorization = raw.get("authorization")
    auth_type = None
    if isinstance(authorization, dict):
        auth_type = authorization.get("type")
    return Route(
        path=path,
        methods=tuple(method.upper() for method in methods),
        backend=_backend(raw.get("backend")),
        authorization_type=auth_type,
    )


def _policies(raw: dict) -> Policies:
    if raw is None:
        return Policies()
    if not isinstance(raw, dict):
        raise SpecError("requestPolicies must be an object")
    authentication = raw.get("authentication") or {}
    if not isinstance(authentication, dict):
        raise SpecError("requestPolicies.authentication must be an object")
    cors = raw.get("cors") or {}
    origins = cors.get("allowedOrigins") if isinstance(cors, dict) else None
    rate = raw.get("rateLimiting") or {}
    rate_value = rate.get("rateInRequestsPerSecond") if isinstance(rate, dict) else None
    if rate_value is not None and not isinstance(rate_value, (int, float)):
        raise SpecError("rateInRequestsPerSecond must be a number")
    return Policies(
        authentication_type=authentication.get("type"),
        anonymous_access_allowed=bool(authentication.get("isAnonymousAccessAllowed", False)),
        cors_origins=tuple(origins) if isinstance(origins, list) else (),
        rate_limit_per_second=float(rate_value) if rate_value is not None else None,
    )


def load_spec(path: str | Path) -> Deployment:
    """Read a deployment specification and return it as objects."""
    try:
        raw = json.loads(Path(path).read_text())
    except OSError as exc:
        raise SpecError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SpecError(f"{path} is not valid JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise SpecError(f"{path} must hold a JSON object")
    display_name = raw.get("displayName")
    if not isinstance(display_name, str) or not display_name:
        raise SpecError(f"{path} needs a displayName")
    path_prefix = raw.get("pathPrefix", "/")
    if not isinstance(path_prefix, str) or not path_prefix.startswith("/"):
        raise SpecError("pathPrefix must start with /")
    routes_raw = raw.get("routes", [])
    if not isinstance(routes_raw, list):
        raise SpecError("routes must be a list")

    return Deployment(
        display_name=display_name,
        path_prefix=path_prefix.rstrip("/"),
        routes=[_route(entry, index) for index, entry in enumerate(routes_raw)],
        policies=_policies(raw.get("requestPolicies")),
    )

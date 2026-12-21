"""The audit rules. Each rule returns findings for one deployment."""

from __future__ import annotations

from dataclasses import dataclass

from .spec import KNOWN_BACKENDS, Deployment, Route

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    target: str
    message: str

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "target": self.target,
            "message": self.message,
        }


def _effective_auth(route: Route, deployment: Deployment) -> str:
    """The authentication a request to this route goes through."""
    if route.authorization_type:
        return route.authorization_type
    if deployment.policies.authentication_type:
        return deployment.policies.authentication_type
    return "ANONYMOUS"


def _is_anonymous(route: Route, deployment: Deployment) -> bool:
    return _effective_auth(route, deployment) == "ANONYMOUS"


def check_paths(deployment: Deployment) -> list[Finding]:
    """APIGW001: a route path has to sit under the deployment prefix."""
    findings = []
    for route in deployment.routes:
        if not route.path.startswith("/"):
            findings.append(
                Finding("APIGW001", "high", route.path, "route path does not start with /")
            )
        elif deployment.path_prefix and not route.path.startswith(deployment.path_prefix):
            findings.append(
                Finding(
                    "APIGW001",
                    "high",
                    route.path,
                    f"route path is outside the deployment prefix {deployment.path_prefix}",
                )
            )
    return findings


def check_methods(deployment: Deployment) -> list[Finding]:
    """APIGW002: a route without methods matches nothing."""
    return [
        Finding("APIGW002", "high", route.path, "route has no methods, so it can never match")
        for route in deployment.routes
        if not route.methods
    ]


def check_anonymous_mutations(deployment: Deployment) -> list[Finding]:
    """APIGW003: an anonymous route that writes is an open door."""
    return [
        Finding(
            "APIGW003",
            "high",
            route.path,
            f"{','.join(route.methods)} is reachable without authentication",
        )
        for route in deployment.routes
        if route.is_mutating and _is_anonymous(route, deployment)
    ]


def check_plaintext_backends(deployment: Deployment) -> list[Finding]:
    """APIGW004: an HTTP backend over http:// sends traffic in the clear."""
    findings = []
    for route in deployment.routes:
        url = route.backend.url or ""
        if route.backend.type == "HTTP_BACKEND" and not url.startswith("https://"):
            findings.append(
                Finding(
                    "APIGW004",
                    "high",
                    route.path,
                    f"HTTP backend url {url or '(empty)'} is not https",
                )
            )
    return findings


def check_backend_targets(deployment: Deployment) -> list[Finding]:
    """APIGW005/006: the backend has to name its target, and the type has to be known."""
    findings = []
    for route in deployment.routes:
        backend = route.backend
        if backend.type not in KNOWN_BACKENDS:
            findings.append(
                Finding(
                    "APIGW006",
                    "high",
                    route.path,
                    f"backend type {backend.type} is not one this audit knows",
                )
            )
        elif backend.type == "ORACLE_FUNCTIONS_BACKEND" and not backend.function_id:
            findings.append(
                Finding("APIGW005", "high", route.path, "function backend has no functionId")
            )
        elif backend.type == "HTTP_BACKEND" and not backend.url:
            findings.append(
                Finding("APIGW005", "high", route.path, "HTTP backend has no url")
            )
    return findings


def check_duplicates(deployment: Deployment) -> list[Finding]:
    """APIGW007: the same path and method twice means the second one never runs."""
    seen: dict[tuple[str, str], int] = {}
    findings = []
    for route in deployment.routes:
        for method in route.methods:
            key = (route.path, method)
            if key in seen:
                findings.append(
                    Finding(
                        "APIGW007",
                        "medium",
                        route.path,
                        f"{method} {route.path} is declared more than once",
                    )
                )
            else:
                seen[key] = 1
    return findings


def check_deployment_shape(deployment: Deployment) -> list[Finding]:
    """APIGW008: a deployment with no routes publishes nothing."""
    if deployment.routes:
        return []
    return [
        Finding(
            "APIGW008",
            "high",
            deployment.display_name,
            "the deployment has no routes",
        )
    ]


def check_authentication_policy(deployment: Deployment) -> list[Finding]:
    """APIGW009: no authentication policy at all means every route is anonymous."""
    if deployment.policies.authentication_type:
        return []
    return [
        Finding(
            "APIGW009",
            "medium",
            deployment.display_name,
            "requestPolicies.authentication is not set, so every route is anonymous",
        )
    ]


def check_cors(deployment: Deployment) -> list[Finding]:
    """APIGW010: a wildcard origin with credentials is a confused deputy."""
    if "*" not in deployment.policies.cors_origins:
        return []
    severity = "high" if deployment.policies.anonymous_access_allowed else "medium"
    return [
        Finding(
            "APIGW010",
            severity,
            deployment.display_name,
            "CORS allows every origin with *",
        )
    ]


def check_rate_limiting(deployment: Deployment) -> list[Finding]:
    """APIGW011: an anonymous route without a rate limit is free to hammer."""
    if deployment.policies.rate_limit_per_second is not None:
        return []
    anonymous = []
    seen: set[str] = set()
    for route in deployment.routes:
        if _is_anonymous(route, deployment) and route.path not in seen:
            seen.add(route.path)
            anonymous.append(route)
    return [
        Finding(
            "APIGW011",
            "medium",
            route.path,
            "route is anonymous and the deployment sets no rate limit",
        )
        for route in anonymous
    ]


def check_timeouts(deployment: Deployment) -> list[Finding]:
    """APIGW012: a connect timeout outside 1..60 seconds is a typo or a hang."""
    findings = []
    for route in deployment.routes:
        timeout = route.backend.connect_timeout_in_seconds
        if timeout is None:
            continue
        if timeout < 1 or timeout > 60:
            findings.append(
                Finding(
                    "APIGW012",
                    "low",
                    route.path,
                    f"connectTimeoutInSeconds {timeout} is outside 1..60",
                )
            )
    return findings


RULES = (
    check_paths,
    check_methods,
    check_anonymous_mutations,
    check_plaintext_backends,
    check_backend_targets,
    check_duplicates,
    check_deployment_shape,
    check_authentication_policy,
    check_cors,
    check_rate_limiting,
    check_timeouts,
)


def audit(deployment: Deployment) -> list[Finding]:
    """Run every rule and return the findings, worst first."""
    findings: list[Finding] = []
    for rule in RULES:
        findings.extend(rule(deployment))
    return sorted(findings, key=lambda f: (SEVERITY_ORDER[f.severity], f.code, f.target))

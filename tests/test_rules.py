"""Each audit rule and the ordering of the findings."""

import unittest

from gatewayaudit.rules import audit
from gatewayaudit.spec import Backend, Policies

from .helpers import FUNCTION, deployment, route


class CleanDeploymentTest(unittest.TestCase):
    def test_a_tidy_deployment_has_no_findings(self):
        self.assertEqual(audit(deployment()), [])


class PathRuleTest(unittest.TestCase):
    def test_route_outside_the_prefix_is_high(self):
        findings = audit(deployment(routes=[route(path="/admin/reset")]))
        codes = [f.code for f in findings]
        self.assertIn("APIGW001", codes)
        self.assertEqual(findings[0].severity, "high")

    def test_route_without_a_leading_slash_is_high(self):
        findings = audit(deployment(routes=[route(path="v1/orders")]))
        self.assertIn("APIGW001", [f.code for f in findings])


class MethodRuleTest(unittest.TestCase):
    def test_route_without_methods_is_high(self):
        findings = audit(deployment(routes=[route(methods=())]))
        self.assertIn("APIGW002", [f.code for f in findings])


class AnonymousRuleTest(unittest.TestCase):
    def test_anonymous_write_is_high(self):
        findings = audit(
            deployment(routes=[route(methods=("POST",), auth="ANONYMOUS")])
        )
        self.assertIn("APIGW003", [f.code for f in findings])

    def test_anonymous_read_is_fine_when_the_policy_is_set(self):
        findings = audit(deployment(routes=[route(methods=("GET",), auth="ANONYMOUS")]))
        self.assertNotIn("APIGW003", [f.code for f in findings])

    def test_missing_global_auth_makes_a_write_anonymous(self):
        policies = Policies(cors_origins=("https://shop.example.com",), rate_limit_per_second=10.0)
        findings = audit(deployment(routes=[route(methods=("DELETE",))], policies=policies))
        self.assertIn("APIGW003", [f.code for f in findings])


class BackendRuleTest(unittest.TestCase):
    def test_plaintext_http_backend_is_high(self):
        backend = Backend(type="HTTP_BACKEND", url="http://internal.example.com")
        findings = audit(deployment(routes=[route(backend=backend)]))
        self.assertIn("APIGW004", [f.code for f in findings])

    def test_https_backend_passes(self):
        backend = Backend(type="HTTP_BACKEND", url="https://internal.example.com")
        findings = audit(deployment(routes=[route(backend=backend)]))
        self.assertNotIn("APIGW004", [f.code for f in findings])

    def test_function_backend_without_an_id_is_high(self):
        backend = Backend(type="ORACLE_FUNCTIONS_BACKEND")
        findings = audit(deployment(routes=[route(backend=backend)]))
        self.assertIn("APIGW005", [f.code for f in findings])

    def test_unknown_backend_type_is_high(self):
        backend = Backend(type="GRPC_BACKEND", url="https://grpc.example.com")
        findings = audit(deployment(routes=[route(backend=backend)]))
        self.assertIn("APIGW006", [f.code for f in findings])


class DuplicateRuleTest(unittest.TestCase):
    def test_the_same_path_and_method_twice_is_medium(self):
        findings = audit(deployment(routes=[route(), route()]))
        duplicates = [f for f in findings if f.code == "APIGW007"]
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0].severity, "medium")

    def test_the_same_path_with_another_method_is_fine(self):
        findings = audit(deployment(routes=[route(methods=("GET",)), route(methods=("POST",))]))
        self.assertNotIn("APIGW007", [f.code for f in findings])


class ShapeRuleTest(unittest.TestCase):
    def test_empty_deployment_is_high(self):
        findings = audit(deployment(routes=[]))
        self.assertIn("APIGW008", [f.code for f in findings])


class PolicyRuleTest(unittest.TestCase):
    def test_missing_authentication_policy_is_medium(self):
        policies = Policies(cors_origins=("https://shop.example.com",), rate_limit_per_second=5.0)
        findings = audit(deployment(policies=policies))
        self.assertIn("APIGW009", [f.code for f in findings])

    def test_wildcard_cors_is_medium_when_access_is_not_anonymous(self):
        policies = Policies(
            authentication_type="JWT_AUTHENTICATION",
            cors_origins=("*",),
            rate_limit_per_second=5.0,
        )
        findings = audit(deployment(policies=policies))
        cors = [f for f in findings if f.code == "APIGW010"]
        self.assertEqual(cors[0].severity, "medium")

    def test_wildcard_cors_with_anonymous_access_is_high(self):
        policies = Policies(
            authentication_type="JWT_AUTHENTICATION",
            anonymous_access_allowed=True,
            cors_origins=("*",),
            rate_limit_per_second=5.0,
        )
        findings = audit(deployment(policies=policies))
        cors = [f for f in findings if f.code == "APIGW010"]
        self.assertEqual(cors[0].severity, "high")

    def test_anonymous_route_without_a_rate_limit_is_medium(self):
        policies = Policies(
            authentication_type="JWT_AUTHENTICATION",
            cors_origins=("https://shop.example.com",),
        )
        findings = audit(deployment(routes=[route(auth="ANONYMOUS")], policies=policies))
        self.assertIn("APIGW011", [f.code for f in findings])

    def test_rate_limit_reported_once_per_path(self):
        policies = Policies(
            authentication_type="JWT_AUTHENTICATION",
            cors_origins=("https://shop.example.com",),
        )
        findings = audit(
            deployment(routes=[route(auth="ANONYMOUS"), route(auth="ANONYMOUS")], policies=policies)
        )
        self.assertEqual(len([f for f in findings if f.code == "APIGW011"]), 1)


class TimeoutRuleTest(unittest.TestCase):
    def test_a_long_connect_timeout_is_low(self):
        backend = Backend(type="ORACLE_FUNCTIONS_BACKEND", function_id=FUNCTION, connect_timeout_in_seconds=300)
        findings = audit(deployment(routes=[route(backend=backend)]))
        timeouts = [f for f in findings if f.code == "APIGW012"]
        self.assertEqual(timeouts[0].severity, "low")

    def test_a_normal_connect_timeout_passes(self):
        backend = Backend(type="ORACLE_FUNCTIONS_BACKEND", function_id=FUNCTION, connect_timeout_in_seconds=10)
        findings = audit(deployment(routes=[route(backend=backend)]))
        self.assertNotIn("APIGW012", [f.code for f in findings])


class OrderingTest(unittest.TestCase):
    def test_findings_are_ordered_worst_first(self):
        backend = Backend(type="HTTP_BACKEND", url="http://internal.example.com", connect_timeout_in_seconds=300)
        findings = audit(deployment(routes=[route(methods=("POST",), backend=backend)]))
        severities = [f.severity for f in findings]
        self.assertEqual(severities, sorted(severities, key=["high", "medium", "low"].index))
        self.assertEqual(findings[0].severity, "high")

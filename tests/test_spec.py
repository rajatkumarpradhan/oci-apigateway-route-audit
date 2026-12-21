"""Reading and validating a deployment specification."""

import tempfile
import unittest
from pathlib import Path

from gatewayaudit.spec import SpecError, load_spec

BASE = {
    "displayName": "orders-api",
    "pathPrefix": "/v1",
    "routes": [
        {
            "path": "/v1/orders",
            "methods": ["get", "POST"],
            "backend": {"type": "ORACLE_FUNCTIONS_BACKEND", "functionId": "ocid1.fnfunc.x"},
        }
    ],
    "requestPolicies": {
        "authentication": {"type": "JWT_AUTHENTICATION"},
        "cors": {"allowedOrigins": ["https://shop.example.com"]},
        "rateLimiting": {"rateInRequestsPerSecond": 25},
    },
}


class LoadSpecTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "spec.json"

    def tearDown(self):
        self.tmp.cleanup()

    def _load(self, payload):
        import json

        self.path.write_text(json.dumps(payload))
        return load_spec(self.path)

    def test_reads_routes_and_policies(self):
        deployment = self._load(BASE)
        self.assertEqual(deployment.display_name, "orders-api")
        self.assertEqual(deployment.path_prefix, "/v1")
        self.assertEqual(len(deployment.routes), 1)
        self.assertEqual(deployment.routes[0].methods, ("GET", "POST"))
        self.assertEqual(deployment.policies.rate_limit_per_second, 25.0)
        self.assertEqual(deployment.policies.cors_origins, ("https://shop.example.com",))

    def test_missing_display_name_is_rejected(self):
        payload = {k: v for k, v in BASE.items() if k != "displayName"}
        with self.assertRaises(SpecError):
            self._load(payload)

    def test_path_prefix_without_slash_is_rejected(self):
        with self.assertRaises(SpecError):
            self._load({**BASE, "pathPrefix": "v1"})

    def test_route_without_methods_is_rejected(self):
        payload = {**BASE, "routes": [{"path": "/v1/orders", "methods": "GET", "backend": {"type": "HTTP_BACKEND"}}]}
        with self.assertRaises(SpecError):
            self._load(payload)

    def test_backend_without_type_is_rejected(self):
        payload = {**BASE, "routes": [{"path": "/v1/orders", "methods": ["GET"], "backend": {}}]}
        with self.assertRaises(SpecError):
            self._load(payload)

    def test_bad_json_is_rejected(self):
        self.path.write_text("{oops")
        with self.assertRaises(SpecError):
            load_spec(self.path)

    def test_missing_file_is_rejected(self):
        with self.assertRaises(SpecError):
            load_spec(Path(self.tmp.name) / "absent.json")

    def test_policies_are_optional(self):
        payload = {k: v for k, v in BASE.items() if k != "requestPolicies"}
        deployment = self._load(payload)
        self.assertIsNone(deployment.policies.authentication_type)
        self.assertEqual(deployment.policies.cors_origins, ())

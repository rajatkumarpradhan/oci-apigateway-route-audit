"""The command line: output shape and exit codes."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from gatewayaudit.cli import main

CLEAN = {
    "displayName": "orders-api",
    "pathPrefix": "/v1",
    "routes": [
        {
            "path": "/v1/orders",
            "methods": ["GET"],
            "backend": {"type": "ORACLE_FUNCTIONS_BACKEND", "functionId": "ocid1.fnfunc.x"},
            "authorization": {"type": "JWT_AUTHENTICATION"},
        }
    ],
    "requestPolicies": {
        "authentication": {"type": "JWT_AUTHENTICATION"},
        "cors": {"allowedOrigins": ["https://shop.example.com"]},
        "rateLimiting": {"rateInRequestsPerSecond": 10},
    },
}

BROKEN = {
    "displayName": "checkout-api",
    "pathPrefix": "/v1",
    "routes": [
        {
            "path": "/v1/checkout",
            "methods": ["POST"],
            "backend": {"type": "HTTP_BACKEND", "url": "http://internal.example.com"},
        }
    ],
}


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _spec(self, name, payload):
        path = self.root / name
        path.write_text(json.dumps(payload))
        return path

    def _run(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_clean_spec_exits_zero(self):
        code, out, _ = self._run(str(self._spec("clean.json", CLEAN)))
        self.assertEqual(code, 0)
        self.assertIn("0 findings", out)
        self.assertIn("no findings", out)

    def test_broken_spec_reports_findings(self):
        code, out, _ = self._run(str(self._spec("broken.json", BROKEN)))
        self.assertEqual(code, 0)
        self.assertIn("APIGW003", out)

    def test_fail_on_high_exits_two(self):
        code, _, _ = self._run(str(self._spec("broken.json", BROKEN)), "--fail-on", "high")
        self.assertEqual(code, 2)

    def test_fail_on_high_passes_a_clean_spec(self):
        code, _, _ = self._run(str(self._spec("clean.json", CLEAN)), "--fail-on", "high")
        self.assertEqual(code, 0)

    def test_json_output_parses(self):
        code, out, _ = self._run(str(self._spec("broken.json", BROKEN)), "--json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["deployment"], "checkout-api")
        self.assertGreater(payload["counts"]["high"], 0)

    def test_missing_file_is_a_usage_error(self):
        code, _, err = self._run(str(self.root / "absent.json"))
        self.assertEqual(code, 1)
        self.assertIn("cannot read", err)

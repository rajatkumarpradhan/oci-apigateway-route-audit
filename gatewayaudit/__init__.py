"""gatewayaudit - audit an OCI API Gateway deployment specification.

The audit reads the deployment specification as JSON: the routes, their
backends and the request policies that apply to them. It reports what would
expose the gateway, and it never talks to the OCI API, so it runs offline and
in CI against a checked in spec.
"""

__version__ = "1.0.0"

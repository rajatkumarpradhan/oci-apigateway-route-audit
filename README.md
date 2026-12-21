# oci-apigateway-route-audit

Audit an OCI API Gateway deployment specification before it goes live. The
audit reads the routes, their backends and the request policies as JSON and
reports what would expose the gateway: an anonymous route that writes, a
backend over plain http, a route outside the deployment prefix, a duplicate
path and method, wildcard CORS, a missing rate limit, a connect timeout that
is really a hang.

```
checkout-api: 5 routes, 15 findings high=7 medium=7 low=1
  [high] APIGW001 /admin/reset: route path is outside the deployment prefix /v1
  [high] APIGW002 /v1/ping: route has no methods, so it can never match
  [high] APIGW003 /admin/reset: POST is reachable without authentication
  [high] APIGW003 /v1/checkout: POST is reachable without authentication
  [high] APIGW004 /v1/checkout: HTTP backend url http://internal.example.com/checkout is not https
  [high] APIGW005 /v1/orders: function backend has no functionId
  [high] APIGW006 /admin/reset: backend type GRPC_BACKEND is not one this audit knows
  [medium] APIGW007 /v1/orders: GET /v1/orders is declared more than once
  [medium] APIGW009 checkout-api: requestPolicies.authentication is not set, so every route is anonymous
  [medium] APIGW010 checkout-api: CORS allows every origin with *
  [medium] APIGW011 /admin/reset: route is anonymous and the deployment sets no rate limit
  [medium] APIGW011 /v1/checkout: route is anonymous and the deployment sets no rate limit
  [medium] APIGW011 /v1/orders: route is anonymous and the deployment sets no rate limit
  [medium] APIGW011 /v1/ping: route is anonymous and the deployment sets no rate limit
  [low] APIGW012 /v1/checkout: connectTimeoutInSeconds 300 is outside 1..60
```

The clean sample, `samples/spec-clean.json`, reports no findings and exits 0.
The broken one above reports fifteen findings and exits 2 with `--fail-on high`,
which is how a pipeline blocks a deployment that would publish an open door.

## The rules

| code | severity | what it catches |
| --- | --- | --- |
| APIGW001 | high | route path outside the deployment prefix, or not starting with `/` |
| APIGW002 | high | route with no methods, so it never matches |
| APIGW003 | high | mutating method reachable without authentication |
| APIGW004 | high | HTTP backend whose url is not https |
| APIGW005 | high | function backend with no functionId, or HTTP backend with no url |
| APIGW006 | high | backend type the audit does not know |
| APIGW007 | medium | the same path and method declared twice |
| APIGW008 | high | a deployment with no routes |
| APIGW009 | medium | no authentication policy, so every route is anonymous |
| APIGW010 | medium / high | CORS `*`, high when anonymous access is also allowed |
| APIGW011 | medium | anonymous route with no deployment rate limit |
| APIGW012 | low | connect timeout outside 1..60 seconds |

Findings are ordered worst first, so the first line of output is the one that
matters. Each finding names the route or the deployment and says what is
wrong, not just which rule fired.

## Quick start

```bash
git clone https://github.com/rajatkumarpradhan/oci-apigateway-route-audit
cd oci-apigateway-route-audit

python3 -m gatewayaudit.cli samples/spec-clean.json
python3 -m gatewayaudit.cli samples/spec-broken.json --fail-on high --json
```

Exit codes: `0` audited, `1` the specification could not be read, `2` findings
at the chosen severity or worse.

## The specification format

The audit reads the deployment specification as JSON, the same parts the
Terraform resource takes:

```json
{
  "displayName": "orders-api",
  "pathPrefix": "/v1",
  "routes": [
    {
      "path": "/v1/orders",
      "methods": ["GET"],
      "backend": {"type": "ORACLE_FUNCTIONS_BACKEND", "functionId": "ocid1.fnfunc...", "connectTimeoutInSeconds": 10},
      "authorization": {"type": "JWT_AUTHENTICATION"}
    }
  ],
  "requestPolicies": {
    "authentication": {"type": "JWT_AUTHENTICATION", "isAnonymousAccessAllowed": false},
    "cors": {"allowedOrigins": ["https://shop.example.com"]},
    "rateLimiting": {"rateKey": "CLIENT_IP", "rateInRequestsPerSecond": 50}
  }
}
```

A route level `authorization` overrides the deployment policy, which is how a
health check stays public while everything else needs a token. The loader
rejects a specification with no display name, a prefix without a slash, a
route without a methods list or a backend without a type, instead of auditing
half a document.

## Terraform

`terraform/` plans the gateway and one deployment with the same routes and
policies the audit checks: a public endpoint, JWT authentication, CORS for one
origin, rate limiting per client IP, and routes whose backend is a function.
Validations on the variables reject a prefix without a slash, an unknown
endpoint type and a route with no methods before a plan runs.

```bash
cd terraform
terraform init -backend=false
terraform validate
terraform test     # six mocked runs, three of them expected validation failures
```

## Tests

```
python3 -m unittest discover -s tests -t . -v    # 36 tests
terraform test                                   # 6 runs, 6 assertions, 3 expected failures
```

The tests cover the loader rejections, every rule including the severity
split on wildcard CORS, the per path deduplication of the rate limit finding,
the worst first ordering, the CLI exit codes and the JSON output. The
Terraform tests run against a mocked provider and need no credentials.

## Deployment status

**Not deployed.** No gateway, deployment or function exists for this
repository, and the audit has never run against a live gateway. The Terraform
tests plan against a mocked provider; `terraform test` never creates anything.
`samples/spec-clean.json` and `samples/spec-broken.json` are written examples,
not exports from a tenancy. Treat the rules as a review aid: they catch the
mistakes that are easy to make in a deployment specification, and they do not
replace reading the gateway's WAF, mutual TLS and usage plan settings, which
this audit does not model.

## Limits

- The specification is read from JSON; there is no import from a live gateway.
- WAF, mutual TLS, usage plans and dynamic authentication are not audited.
- The severity of a finding is fixed per rule except for wildcard CORS, which
  depends on whether anonymous access is allowed.

MIT licensed.

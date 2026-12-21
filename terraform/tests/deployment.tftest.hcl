# The provider is mocked, so the tests plan the gateway and deployment without
# credentials or a real tenancy.
mock_provider "oci" {}

variables {
  tenancy_ocid   = "ocid1.tenancy.oc1..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  region         = "ap-mumbai-1"
  compartment_id = "ocid1.compartment.oc1..aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  subnet_id      = "ocid1.subnet.oc1.ap-mumbai-1.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
}

run "plans_one_route" {
  command = plan

  assert {
    condition     = output.route_count == 1
    error_message = "the default deployment should publish one route."
  }

  assert {
    condition     = output.public_endpoint == true
    error_message = "the sample gateway should be public."
  }
}

run "accepts_two_routes" {
  command = plan

  variables {
    routes = [
      {
        path                       = "/v1/orders"
        methods                    = ["GET"]
        backend_type               = "ORACLE_FUNCTIONS_BACKEND"
        function_id                = "ocid1.fnfunc.oc1.ap-mumbai-1.example"
        connect_timeout_in_seconds = 10
      },
      {
        path                       = "/v1/health"
        methods                    = ["GET"]
        backend_type               = "STOCK_RESPONSE_BACKEND"
        function_id                = ""
        connect_timeout_in_seconds = 5
      }
    ]
  }

  assert {
    condition     = output.route_count == 2
    error_message = "two routes should be planned."
  }
}

run "private_gateway_is_not_public" {
  command = plan

  variables {
    endpoint_type = "PRIVATE"
  }

  assert {
    condition     = output.public_endpoint == false
    error_message = "a private gateway should not report a public endpoint."
  }
}

run "rejects_a_prefix_without_a_slash" {
  command = plan

  variables {
    path_prefix = "v1"
  }

  expect_failures = [var.path_prefix]
}

run "rejects_an_unknown_endpoint_type" {
  command = plan

  variables {
    endpoint_type = "INTERNAL"
  }

  expect_failures = [var.endpoint_type]
}

run "rejects_a_route_without_methods" {
  command = plan

  variables {
    routes = [
      {
        path                       = "/v1/orders"
        methods                    = []
        backend_type               = "ORACLE_FUNCTIONS_BACKEND"
        function_id                = "ocid1.fnfunc.oc1.ap-mumbai-1.example"
        connect_timeout_in_seconds = 10
      }
    ]
  }

  expect_failures = [var.routes]
}

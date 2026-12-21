terraform {
  required_version = ">= 1.9.0"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = ">= 6.0.0"
    }
  }
}

provider "oci" {
  tenancy_ocid = var.tenancy_ocid
  region       = var.region
}

# The gateway is the front door. A private endpoint needs a private subnet;
# the sample uses a public endpoint with the subnet the caller supplies.
resource "oci_apigateway_gateway" "this" {
  compartment_id = var.compartment_id
  display_name   = var.gateway_display_name
  endpoint_type  = var.endpoint_type
  subnet_id      = var.subnet_id

  freeform_tags = {
    managed_by = "gatewayaudit"
  }
}

# One deployment, with the routes and policies the audit checks. The
# specification is written as blocks so terraform validate catches a wrong
# attribute before a plan runs.
resource "oci_apigateway_deployment" "this" {
  compartment_id = var.compartment_id
  display_name   = var.deployment_display_name
  gateway_id     = oci_apigateway_gateway.this.id
  path_prefix    = var.path_prefix

  specification {
    request_policies {
      authentication {
        type = "JWT_AUTHENTICATION"
      }

      cors {
        allowed_origins = var.allowed_origins
        allowed_methods = ["GET"]
      }

      rate_limiting {
        rate_key                    = "CLIENT_IP"
        rate_in_requests_per_second = var.rate_limit_per_second
      }
    }

    dynamic "routes" {
      for_each = var.routes

      content {
        path    = routes.value.path
        methods = routes.value.methods

        backend {
          type                       = routes.value.backend_type
          function_id                = routes.value.function_id
          connect_timeout_in_seconds = routes.value.connect_timeout_in_seconds
        }
      }
    }
  }
}

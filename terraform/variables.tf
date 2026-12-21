variable "tenancy_ocid" {
  description = "Tenancy OCID. Only needed for a real plan or apply."
  type        = string
}

variable "region" {
  description = "Region identifier, for example ap-mumbai-1."
  type        = string
}

variable "compartment_id" {
  description = "Compartment for the gateway and deployment."
  type        = string
}

variable "subnet_id" {
  description = "Subnet the gateway attaches to."
  type        = string
}

variable "gateway_display_name" {
  description = "Gateway display name."
  type        = string
  default     = "orders-gateway"
}

variable "deployment_display_name" {
  description = "Deployment display name."
  type        = string
  default     = "orders-api"
}

variable "endpoint_type" {
  description = "PUBLIC or PRIVATE."
  type        = string
  default     = "PUBLIC"

  validation {
    condition     = contains(["PUBLIC", "PRIVATE"], var.endpoint_type)
    error_message = "endpoint_type must be PUBLIC or PRIVATE."
  }
}

variable "path_prefix" {
  description = "Prefix every route has to sit under."
  type        = string
  default     = "/v1"

  validation {
    condition     = startswith(var.path_prefix, "/")
    error_message = "path_prefix must start with /."
  }
}

variable "allowed_origins" {
  description = "CORS origins. A wildcard is allowed here but the audit flags it."
  type        = list(string)
  default     = ["https://shop.example.com"]

  validation {
    condition     = length(var.allowed_origins) > 0
    error_message = "allowed_origins must not be empty."
  }
}

variable "rate_limit_per_second" {
  description = "Requests per second per client IP."
  type        = number
  default     = 50

  validation {
    condition     = var.rate_limit_per_second > 0
    error_message = "rate_limit_per_second must be greater than zero."
  }
}

variable "routes" {
  description = "Routes to publish. Every path has to sit under path_prefix."
  type = list(object({
    path                       = string
    methods                    = list(string)
    backend_type               = string
    function_id                = string
    connect_timeout_in_seconds = number
  }))
  default = [
    {
      path                       = "/v1/orders"
      methods                    = ["GET"]
      backend_type               = "ORACLE_FUNCTIONS_BACKEND"
      function_id                = "ocid1.fnfunc.oc1.ap-mumbai-1.example"
      connect_timeout_in_seconds = 10
    }
  ]

  validation {
    condition     = alltrue([for route in var.routes : startswith(route.path, "/")])
    error_message = "every route path must start with /."
  }

  validation {
    condition     = alltrue([for route in var.routes : length(route.methods) > 0])
    error_message = "every route needs at least one method."
  }
}

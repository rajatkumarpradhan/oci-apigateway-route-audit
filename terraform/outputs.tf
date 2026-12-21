output "gateway_id" {
  description = "OCID of the gateway."
  value       = oci_apigateway_gateway.this.id
}

output "deployment_id" {
  description = "OCID of the deployment."
  value       = oci_apigateway_deployment.this.id
}

output "deployment_endpoint" {
  description = "Hostname the deployment answers on."
  value       = oci_apigateway_deployment.this.endpoint
}

output "route_count" {
  description = "How many routes the deployment publishes."
  value       = length(var.routes)
}

output "public_endpoint" {
  description = "Whether the gateway takes traffic from the internet."
  value       = var.endpoint_type == "PUBLIC"
}

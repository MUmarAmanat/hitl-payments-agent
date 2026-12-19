output "artifact_bucket" {
  description = "Name of the S3 bucket holding the runtime artifact."
  value       = module.storage.artifact_bucket_name
}

output "table_names" {
  description = "DynamoDB table names keyed by logical name."
  value       = module.storage.table_names
}

output "runtime_id" {
  description = "ID of the AgentCore runtime."
  value       = module.runtime.runtime_id
}

output "runtime_arn" {
  description = "ARN of the AgentCore runtime."
  value       = module.runtime.runtime_arn
}

output "runtime_name" {
  description = "Name of the AgentCore runtime."
  value       = module.runtime.runtime_name
}

output "endpoint_name" {
  description = "Name of the agent runtime endpoint."
  value       = module.runtime.endpoint_name
}

output "endpoint_arn" {
  description = "ARN of the agent runtime endpoint."
  value       = module.runtime.endpoint_arn
}

output "demo_user_name" {
  description = "Name of the demo IAM user for the local Streamlit app."
  value       = module.demo_user.user_name
}

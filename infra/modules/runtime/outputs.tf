output "runtime_id" {
  description = "ID of the AgentCore runtime."
  value       = aws_bedrockagentcore_agent_runtime.agent.agent_runtime_id
}

output "runtime_arn" {
  description = "ARN of the AgentCore runtime."
  value       = aws_bedrockagentcore_agent_runtime.agent.agent_runtime_arn
}

output "runtime_name" {
  description = "Name of the AgentCore runtime."
  value       = aws_bedrockagentcore_agent_runtime.agent.agent_runtime_name
}

output "endpoint_arn" {
  description = "ARN of the agent runtime endpoint."
  value       = aws_bedrockagentcore_agent_runtime_endpoint.agent.agent_runtime_endpoint_arn
}

output "endpoint_name" {
  description = "Name of the agent runtime endpoint."
  value       = aws_bedrockagentcore_agent_runtime_endpoint.agent.name
}

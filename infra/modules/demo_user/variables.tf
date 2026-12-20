variable "env" {
  description = "The environment for the demo user module"
  type        = string
}

variable "name_prefix" {
  description = "The prefix for the demo user name"
  type        = string
}

variable "runtime_arn" {
  description = "The ARN of the AgentCore runtime role for the demo user"
  type        = string
}

variable "finance_requests_table_arn" {
  description = "The ARN of the finance requests table for the demo user"
  type        = string
}

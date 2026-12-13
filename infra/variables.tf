variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "env" {
  description = "Deployment variable name"
  type        = string
  default     = "dev"
}

variable "name_prefix" {
  description = "Prefix value as per project naming convention"
  type        = string
  default     = "hitl-payments"
}

variable "model_id" {
  description = "Bedrock Model Id"
  type        = string
}

variable "artifact_path" {
  description = "Local path to the agent runtime zip"
  type        = string
  default     = "../dist/agent.zip"
}

variable "approval_threshold" {
  description = "Payment amount above which approval is required."
  type        = number
  default     = 500
}

variable "currency" {
  description = "Currency code for payment amounts."
  type        = string
  default     = "AED"
}

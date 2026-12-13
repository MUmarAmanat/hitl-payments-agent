variable "env" {
  description = "Deployment environment variable"
  type        = string
}

variable "name_prefix" {
  description = "Name prefix for runtime names."
  type        = string
}

variable "model_id" {
  description = "Bedock Model Idhtat have to passed to agentcore runtime"
  type        = string
}

variable "artifact_bucket_name" {
  description = "Artifact bucket name that stores runtime artifact."
  type        = string
}

variable "artifact_bucket_arn" {
  description = "ARN of the artifact bucket."
  type        = string
}

variable "artifact_path" {
  description = "Local path to the runtime zip uploaded to S3."
  type        = string
}

variable "table_arns" {
  description = "DynamoDB table ARNs keyed by logical name."
  type        = map(string)
}

variable "approval_threshold" {
  description = "Payment amount above which approval is required."
  type        = number
}

variable "currency" {
  description = "Currency code for payment amounts."
  type        = string
}


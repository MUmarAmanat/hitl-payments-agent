variable "env" {
  description = "Deployment environment name."
  type        = string
}

variable "name_prefix" {
  description = "Prefix for storage resource names."
  type        = string
}

variable "aws_region" {
  description = "AWS region used by the DynamoDB seed script."
  type        = string
}

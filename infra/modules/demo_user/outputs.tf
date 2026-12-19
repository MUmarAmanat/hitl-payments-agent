output "user_name" {
  description = "Name of the demo IAM user. Use it to create the access key with the AWS CLI."
  value       = aws_iam_user.demo.name
}

output "policy_arn" {
  description = "ARN of the least-privilege policy attached to the demo user."
  value       = aws_iam_policy.demo_user.arn
}
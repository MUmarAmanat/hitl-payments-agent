output "artifact_bucket_name" {
  description = "Bucket name that stores the runtime zip/artifact."
  value       = aws_s3_bucket.artifact.id
}

output "artifact_bucket_arn" {
  description = "ARN of the artifact bucket"
  value       = aws_s3_bucket.artifact.arn
}

output "table_names" {
  description = "DynamoDB tables names"
  value = {
    customers        = aws_dynamodb_table.customers.name
    rate_plans       = aws_dynamodb_table.rate_plans.name
    billing          = aws_dynamodb_table.billing.name
    transactions     = aws_dynamodb_table.transactions.name
    finance_requests = aws_dynamodb_table.finance_requests.name
  }
}

output "tables_arn" {
  description = "ARN of the DynamoDB tables"
  value = {
    customers        = aws_dynamodb_table.customers.arn
    rate_plans       = aws_dynamodb_table.rate_plans.arn
    billing          = aws_dynamodb_table.billing.arn
    transactions     = aws_dynamodb_table.transactions.arn
    finance_requests = aws_dynamodb_table.finance_requests.arn
  }
}

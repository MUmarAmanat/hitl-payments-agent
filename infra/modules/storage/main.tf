resource "aws_s3_bucket" "artifact" {
  bucket_prefix = "${var.name_prefix}-agent-artifacts-"

  tags = {
    Env = var.env
  }
}

resource "aws_s3_bucket_public_access_block" "artifact" {
  bucket = aws_s3_bucket.artifact.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "artifact" {
  bucket = aws_s3_bucket.artifact.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_dynamodb_table" "customers" {
  name         = "${var.name_prefix}-customers"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "customer_id"

  attribute {
    name = "customer_id "
    type = "S"
  }

  tags = {
    Env = var.env
  }
}

resource "aws_dynamodb_table" "rate_plans" {
  name         = "${var.name_prefix}-rate-plans"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "plan_id"

  attribute {
    name = "plan_id"
    type = "S"
  }

  tags = {
    Env = var.env
  }
}

resource "aws_dynamodb_table" "billing" {
  name         = "${var.name_prefix}-billing"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "invoice_id"

  attribute {
    name = "invoice_id"
    type = "S"
  }

  tags = {
    Env = var.env
  }
}

resource "aws_dynamodb_table" "transactions" {
  name         = "${var.name_prefix}-transactions"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "txn_id"

  attribute {
    name = "txn_id"
    type = "S"
  }

  tags = {
    Env = var.env
  }
}


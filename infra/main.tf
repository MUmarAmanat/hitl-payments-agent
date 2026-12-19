provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      project-name = "hitl-payments"
    }
  }
}

module "storage" {
  source = "./modules/storage"

  env         = var.env
  name_prefix = var.name_prefix
  aws_region  = var.aws_region
}

module "runtime" {
  source = "./modules/runtime"

  env                  = var.env
  name_prefix          = var.name_prefix
  model_id             = var.model_id
  artifact_bucket_name = module.storage.artifact_bucket_name
  artifact_bucket_arn  = module.storage.artifact_bucket_arn
  artifact_path        = var.artifact_path
  table_arns           = module.storage.tables_arn
  approval_threshold   = var.approval_threshold
  currency             = var.currency
}

module "demo_user" {
  source = "./modules/demo_user"

  env                        = var.env
  name_prefix                = var.name_prefix
  runtime_arn                = module.runtime.runtime_arn
  endpoint_arn               = module.runtime.endpoint_arn
  finance_requests_table_arn = module.storage.tables_arn["finance_requests"]
}
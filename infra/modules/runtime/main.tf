locals {
  project_root = abspath("${path.module}/../../..")

  artifact_source_files = setunion(
    fileset(local.project_root, "agent/**/*.py"),
    fileset(local.project_root, "main.py"),
    fileset(local.project_root, "pyproject.toml"),
    fileset(local.project_root, "uv.lock"),
    fileset(local.project_root, "scripts/build_agent_dist.py"),
  )

  artifact_source_hash = sha256(join("", [
    for file in sort(local.artifact_source_files) :
    filesha256("${local.project_root}/${file}")
  ]))
}

resource "terraform_data" "agent_artifact_build" {
  triggers_replace = local.artifact_source_hash

  provisioner "local-exec" {
    working_dir = local.project_root
    command     = "uv run python scripts/build_agent_dist.py --project-root . --build-dir build --artifact-path dist/agent.zip"
  }
}

resource "aws_s3_object" "artifact" {
  bucket     = var.artifact_bucket_name
  key        = "agent.zip"
  source     = var.artifact_path
  etag       = md5(local.artifact_source_hash)
  depends_on = [terraform_data.agent_artifact_build]
}

resource "aws_bedrockagentcore_agent_runtime" "agent" {
  agent_runtime_name = "hitl_payment_agent"
  description        = "HITL Payments agent runtime"
  role_arn           = aws_iam_role.runtime.arn

  agent_runtime_artifact {
    code_configuration {
      entry_point = ["main.py"]
      runtime     = "PYTHON_3_13"

      code {
        s3 {
          bucket     = var.artifact_bucket_name
          prefix     = aws_s3_object.artifact.key
          version_id = aws_s3_object.artifact.version_id
        }
      }
    }
  }

  network_configuration {
    network_mode = "PUBLIC"
  }

  environment_variables = {
    ENV                = var.env
    MODEL_ID           = var.model_id
    APPROVAL_THRESHOLD = var.approval_threshold
    CURRENCY           = var.currency
    STORAGE_BACKEND    = "dynamodb"
    DDB_TABLE_PREFIX   = var.name_prefix
  }

  tags = {
    Env = var.env
  }
}

resource "aws_bedrockagentcore_agent_runtime_endpoint" "agent" {
  name             = "hitl_payments_endpoint"
  agent_runtime_id = aws_bedrockagentcore_agent_runtime.agent.agent_runtime_id
  description      = "HITL agentcore runtime endpoint"

  tags = {
    Env = var.env
  }
}



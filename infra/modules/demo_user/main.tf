data "aws_iam_policy_document" "demo_user" {
  # Chat tab: invoke only this runtime through its named endpoint.
  # Chat tab: invoke only this runtime through its DEFAULT endpoint (latest version).
  statement {
    sid     = "InvokeAgentRuntime"
    effect  = "Allow"
    actions = ["bedrock-agentcore:InvokeAgentRuntime"]
    resources = [
      var.runtime_arn,
      "${var.runtime_arn}/runtime-endpoint/DEFAULT",
    ]
  }

  # Approver tab: list, read and decide finance requests only.
  statement {
    sid    = "ManageFinanceRequests"
    effect = "Allow"
    actions = [
      "dynamodb:Scan",
      "dynamodb:GetItem",
      "dynamodb:UpdateItem",
    ]
    resources = [var.finance_requests_table_arn]
  }
}

resource "aws_iam_user" "demo" {
  name = "${var.name_prefix}-demo-user"

  tags = {
    Env = var.env
  }
}

resource "aws_iam_policy" "demo_user" {
  name   = "${var.name_prefix}-demo-user-policy"
  policy = data.aws_iam_policy_document.demo_user.json

  tags = {
    Env = var.env
  }
}

resource "aws_iam_user_policy_attachment" "demo_user" {
  user       = aws_iam_user.demo.name
  policy_arn = aws_iam_policy.demo_user.arn
}
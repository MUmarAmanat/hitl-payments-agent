# HITL Payments Agent

A demo telecom support agent that can issue refunds and credits, with a human approver for large amounts. It is built with [Strands Agents](https://strandsagents.com) hooks, runs on Amazon Bedrock AgentCore, and is provisioned with Terraform.

- **Up to 500 AED:** the refund or credit runs automatically.
- **Above 500 AED:** a hook cancels the tool call and saves a pending request. The payment runs only after a finance approver approves it.
- **PII redaction:** a second hook redacts mobile numbers, email addresses and Emirates IDs in user input, tool results and model replies. Customer names are not redacted.

All customers, bills and transactions are synthetic.

## How it works

1. You ask for a refund in the **Chat** tab of the local Streamlit app, which invokes the agent on AgentCore.
2. If the amount is above the threshold, `PaymentApprovalHook` stops the tool call and stores a `PENDING` request in DynamoDB.
3. An approver approves or rejects the request in the **Approver** tab.
4. If it is approved, the application runs the stored refund or credit once and records the result. If it is rejected, no money moves.

## Prerequisites

- An AWS account, and credentials that can create IAM, S3, DynamoDB and Bedrock AgentCore resources
- Access to a Bedrock model that supports tool use (the demo uses `amazon.nova-lite-v1:0`)
- [uv](https://docs.astral.sh/uv/)
- [Terraform](https://developer.hashicorp.com/terraform/install) 1.5 or later
- [AWS CLI](https://aws.amazon.com/cli/), configured with the credentials above

uv installs Python 3.13 if you don't have it. The deployed resources can incur AWS charges, so [clean up](#clean-up) when you finish.

## Run the demo

Run all commands from the repository root. The defaults use `us-east-1`.

### 1. Clone and install

```bash
git clone https://github.com/MUmarAmanat/hitl-payments-agent.git
cd hitl-payments-agent
uv sync
```

### 2. Create the configuration files

```bash
cp .env.example .env
cp infra/terraform.tfvars.example infra/terraform.tfvars
```

In `infra/terraform.tfvars`, set the model:

```hcl
model_id = "amazon.nova-lite-v1:0"
```

If you change `name_prefix`, set `DDB_TABLE_PREFIX` in `.env` to the same value.

### 3. Deploy to AWS

```bash
terraform -chdir=infra init
terraform -chdir=infra apply
```

This builds and uploads the agent package, creates the AWS resources, and loads the sample data into DynamoDB.

### 4. Connect the Streamlit app

Get the runtime ARN and the demo user name:

```bash
terraform -chdir=infra output -raw runtime_arn
terraform -chdir=infra output -raw demo_user_name
```

Create an access key for the demo user, replacing the name if yours is different:

```bash
aws iam create-access-key --user-name hitl-payments-demo-user
```

Add the values to `.env`:

```dotenv
DEMO_AWS_ACCESS_KEY_ID=<AccessKeyId>
DEMO_AWS_SECRET_ACCESS_KEY=<SecretAccessKey>
DEMO_AWS_REGION=us-east-1
AGENT_RUNTIME_ARN=<runtime_arn>
```

The secret key is shown only once. `.env` is ignored by Git; never commit it.

### 5. Start the app

```bash
uv run streamlit run app.py
```

Open <http://localhost:8501> if the browser doesn't open by itself.

## Try it

The agent may ask you to confirm before it makes a payment. Reply "yes" to continue.

| Try this in the Chat tab | Expected result |
|---|---|
| `Show me the details of customer CUST-0021` | Mobile number, email and Emirates ID are redacted |
| `Refund 100 AED to CUST-0021` | Runs automatically |
| `Refund 600 AED to CUST-0021` | Waits for approval |

For the 600 AED refund:

1. Open the **Approver** tab and select **Refresh**.
2. Select **Approve**, or enter a reason and select **Reject**.
3. Return to the **Chat** tab. The outcome appears within a few seconds.

A refund is paid out of the customer's wallet balance, so it can't be more than that balance. If a refund fails after several tests, use another customer, such as `CUST-0009`, or reset the sample data.

## Configuration

Change these in `infra/terraform.tfvars`, then run `terraform -chdir=infra apply` again:

| Variable | Purpose | Default |
|---|---|---|
| `model_id` | Bedrock model used by the agent | None (required) |
| `approval_threshold` | Largest amount paid without approval | `500` |
| `currency` | Currency code | `AED` |
| `aws_region` | AWS region | `us-east-1` |
| `name_prefix` | Prefix for most resource names | `hitl-payments` |

The deployed agent gets its model, threshold and currency from Terraform, not from your local `.env`.

## Reset the sample data

```bash
uv run python -m scripts.seed_dynamodb
```

This restores the original customer balances and plans. It doesn't delete transactions or finance requests created during the demo.

## Troubleshooting

| Problem | What to check |
|---|---|
| `AccessDeniedException` in the chat | The demo user's keys and `AGENT_RUNTIME_ARN` in `.env`, and that your account can use the Bedrock model |
| `ResourceNotFoundException` | The region, `DDB_TABLE_PREFIX` and `AGENT_RUNTIME_ARN` in `.env` match your deployment |
| Changes to `.env` have no effect | Restart Streamlit, because it caches the AWS clients |
| A request doesn't appear in the Approver tab | Select **Refresh** |

## Clean up

Terraform can't delete the demo user while it has an access key, or the S3 bucket while it contains files. Remove those first:

1. Delete the access key:

   ```bash
   aws iam delete-access-key --user-name hitl-payments-demo-user --access-key-id <AccessKeyId>
   ```

2. Get the bucket name, then use **Empty** in the S3 console to delete all object versions:

   ```bash
   terraform -chdir=infra output -raw artifact_bucket
   ```

3. Delete the remaining resources:

   ```bash
   terraform -chdir=infra destroy
   ```

## Project structure

```text
agent/      Agent, hooks, payment tools, and approval logic
data/       Synthetic CSV data
infra/      Terraform modules: storage, runtime, demo_user
scripts/    Agent package build and DynamoDB seeding
app.py      Local Streamlit app (Chat and Approver tabs)
main.py     AgentCore entry point
```

## Demo limitations

This is a demo, not a production system. The Approver tab has no login, and the same person can request and approve a payment. In production, add authentication for finance staff and prevent people from approving their own requests.

"""Environment-based configuration for the HITL payments agent.

All settings are read from environment variables, optionally loaded from
a local ``.env`` file. No environment-specific values are hardcoded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

VALID_STORAGE_BACKENDS = ("local", "dynamodb")


@dataclass(frozen=True)
class Settings:
    """Typed, immutable container for agent configuration."""

    env: str
    aws_region: str
    model_id: str
    approval_threshold: float
    currency: str
    storage_backend: str
    data_dir: Path
    ddb_customers_table: str
    ddb_rate_plans_table: str
    ddb_billing_table: str
    ddb_transactions_table: str
    ddb_finance_requests_table: str


def load_config(env_file: str = ".env") -> Settings:
    """Build ``Settings`` from environment variables.

    Loads ``env_file`` first (if present), then reads each setting from
    the environment with a development-friendly default.

    Args:
        env_file: Path to the dotenv file to load. Missing files are
            ignored by ``python-dotenv``.

    Returns:
        A fully populated ``Settings`` instance.

    Raises:
        ValueError: If ``STORAGE_BACKEND`` is unknown or
            ``APPROVAL_THRESHOLD`` is not a non-negative number.
    """
    load_dotenv(env_file)

    storage_backend = os.getenv("STORAGE_BACKEND", "local").lower()
    if storage_backend not in VALID_STORAGE_BACKENDS:
        raise ValueError(
            f"STORAGE_BACKEND must be one of {VALID_STORAGE_BACKENDS}, "
            f"got {storage_backend!r}"
        )

    raw_threshold = os.getenv("APPROVAL_THRESHOLD", "500")
    try:
        approval_threshold = float(raw_threshold)
    except ValueError as exc:
        raise ValueError(
            f"APPROVAL_THRESHOLD must be a number, got {raw_threshold!r}"
        ) from exc
    if approval_threshold < 0:
        raise ValueError("APPROVAL_THRESHOLD must be zero or greater")

    table_prefix = os.getenv("DDB_TABLE_PREFIX", "hitl-payments")

    return Settings(
        env=os.getenv("ENV", "dev"),
        aws_region=os.getenv("AWS_REGION", "us-east-1"),
        model_id=os.getenv("MODEL_ID", "amazon.nova-lite-v1:0"),
        approval_threshold=approval_threshold,
        currency=os.getenv("CURRENCY", "AED"),
        storage_backend=storage_backend,
        data_dir=Path(os.getenv("DATA_DIR", "data")),
        ddb_customers_table=os.getenv(
            "DDB_CUSTOMERS_TABLE", f"{table_prefix}-customers"
        ),
        ddb_rate_plans_table=os.getenv(
            "DDB_RATE_PLANS_TABLE", f"{table_prefix}-rate-plans"
        ),
        ddb_billing_table=os.getenv("DDB_BILLING_TABLE", f"{table_prefix}-billing"),
        ddb_transactions_table=os.getenv(
            "DDB_TRANSACTIONS_TABLE", f"{table_prefix}-transactions"
        ),
        ddb_finance_requests_table=os.getenv(
            "DDB_FINANCE_REQUESTS_TABLE", f"{table_prefix}-finance-requests"
        ),
    )

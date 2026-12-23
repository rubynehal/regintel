"""Shared test setup: tests never send traces, even if Langfuse keys are in .env."""
import os

os.environ["REGINTEL_TRACING"] = "0"

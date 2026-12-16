"""FieldProof backend. Loads backend/.env (if present) for local development; hosted deployments set real env vars."""
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:
    pass

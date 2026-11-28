
import os

from dotenv import load_dotenv
from langchain_sarvam import ChatSarvam

load_dotenv()

SARVAM_MODEL = os.getenv("SARVAM_MODEL", "sarvam-105b")


def get_llm():
    """Create the shared Sarvam chat model."""

    api_key = os.getenv("SARVAM_API_KEY")

    if not api_key or not api_key.strip():
        raise ValueError(
            "SARVAM_API_KEY not found. Check your .env file."
        )

    return ChatSarvam(
        model=SARVAM_MODEL,
        api_key=api_key.strip(),
        temperature=0.2,
        max_tokens=4096,
        reasoning_effort="low",
        max_retries=2,
    )

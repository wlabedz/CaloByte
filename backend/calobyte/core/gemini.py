import logging
from functools import cache
from typing import Any

from google import genai

logger = logging.getLogger(__name__)

# On the free tier the Flash models answered in minutes at busy times (3.8-flash: 70-140 s
# per call, 3.6-flash: from 6 s to several minutes); 3.5-flash-lite plans a whole day in ~8 s.
MODEL = "gemini-3.5-flash-lite"
# Fail with a clear error instead of an endless spinner; two rounds fit in Vercel's 60 s limit.
REQUEST_TIMEOUT_S = 25


class AIServiceError(Exception):
    """Gemini could not be reached or rejected the request (quota, expired conversation...)."""


@cache
def get_client() -> genai.Client:
    # Created on first use: CI has no GEMINI_API_KEY and only imports this module.
    return genai.Client()


def create_interaction(**params: Any) -> Any:
    try:
        return get_client().interactions.create(model=MODEL, timeout=REQUEST_TIMEOUT_S, **params)
    except Exception as e:
        # The Interactions API raises its own error classes, not google.genai.errors.APIError,
        # and a missing key raises ValueError, so everything from this call is wrapped.
        logger.exception("Gemini request failed")
        raise AIServiceError(str(e)) from e

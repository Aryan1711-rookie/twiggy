"""Rate-aware model routing. Never retry or replay MCP tool mutations."""
import math
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from groq import AsyncGroq, RateLimitError

from app.config import settings


class GenieRateLimited(Exception):
    def __init__(self, retry_after, models=()):
        self.retry_after = max(1, math.ceil(retry_after))
        self.models = tuple(models)
        self.partial_result = None
        super().__init__("Genie's AI provider is temporarily rate limited.")


def retry_after_seconds(error):
    """Prefer Retry-After, then Groq's human-readable reset duration."""
    response = getattr(error, "response", None)
    headers = response.headers if response is not None else {}
    value = headers.get("retry-after")
    if value:
        try:
            seconds = float(value)
            if math.isfinite(seconds):
                return max(1, math.ceil(seconds))
        except ValueError:
            try:
                date = parsedate_to_datetime(value)
                if date.tzinfo is None:
                    date = date.replace(tzinfo=timezone.utc)
                return max(1, math.ceil(
                    (date - datetime.now(timezone.utc)).total_seconds()
                ))
            except (ValueError, TypeError, OverflowError):
                pass

    match = re.search(
        r"(?:try again in|retry after)\s+((?:\d+(?:\.\d+)?\s*[dhms]\s*)+)",
        str(error), re.IGNORECASE,
    )
    if match:
        weights = {"d": 86400, "h": 3600, "m": 60, "s": 1}
        seconds = sum(
            float(number) * weights[unit.lower()]
            for number, unit in re.findall(
                r"(\d+(?:\.\d+)?)\s*([dhms])", match.group(1),
                re.IGNORECASE,
            )
        )
        return max(1, math.ceil(seconds))

    # If the provider did not specify a reset, avoid a rapid retry storm.
    return 60


def rate_limit_error(error):
    """Unwrap nested AnyIO exception groups without masking other failures."""
    if isinstance(error, GenieRateLimited):
        return error
    if isinstance(error, RateLimitError):
        return GenieRateLimited(retry_after_seconds(error))
    if isinstance(error, BaseExceptionGroup):
        matches = [rate_limit_error(child) for child in error.exceptions]
        if matches and all(match is not None for match in matches):
            return max(matches, key=lambda match: match.retry_after)
    return None


def rate_limit_detail(error):
    result = {
        "code": "provider_rate_limited",
        "message": (
            "Genie's AI provider has reached a usage limit. "
            "Please try again after the indicated reset."
        ),
        "retry_after_seconds": error.retry_after,
    }
    if error.partial_result is not None:
        result["partial_result"] = error.partial_result
        if error.partial_result.get("cart"):
            result["message"] += (
                " Check your current cart before repeating the request."
            )
    return result


class ModelRouter:
    def __init__(self, client, primary, fallbacks=()):
        self.client = client
        self.models = tuple(dict.fromkeys(
            model for model in (primary, *fallbacks) if model
        ))
        self.cooldown_until = {}

    async def complete(self, usage_by_model, **kwargs):
        for model in self.models:
            if self.cooldown_until.get(model, 0) > time.monotonic():
                continue

            usage = usage_by_model.setdefault(model, {
                "requests": 0,
                "responses": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "missing_usage": 0,
            })
            usage["requests"] += 1
            try:
                completion = await self.client.chat.completions.create(
                    model=model, **kwargs
                )
            except RateLimitError as error:
                self.cooldown_until[model] = (
                    time.monotonic() + retry_after_seconds(error)
                )
                continue

            usage["responses"] += 1
            if completion.usage:
                usage["prompt_tokens"] += completion.usage.prompt_tokens
                usage["completion_tokens"] += completion.usage.completion_tokens
            else:
                usage["missing_usage"] += 1
            return completion

        # Each configured model is either cooling down or returned one 429.
        remaining = min(
            self.cooldown_until.get(model, time.monotonic()) - time.monotonic()
            for model in self.models
        )
        raise GenieRateLimited(remaining, self.models)


# SDK retries are disabled. Routing handles one attempt per available model.
model_router = ModelRouter(
    AsyncGroq(
        api_key=settings.groq_api_key.get_secret_value(),
        max_retries=0,
    ),
    settings.groq_model,
    tuple(
        model.strip()
        for model in settings.groq_fallback_models.split(",")
        if model.strip()
    ),
)

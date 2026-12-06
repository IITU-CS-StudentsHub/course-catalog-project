"""Shared timeouts, retry budget and structured responses for OpenAI calls."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from time import monotonic

from openai import APIConnectionError, APIResponseValidationError, APIStatusError, AsyncOpenAI
from pydantic import BaseModel, ValidationError

from config import settings

log = logging.getLogger("api.ai")
TIMEOUT_SECONDS = 20
MAX_OUTPUT_TOKENS = 900


class AIUnavailable(Exception):
    pass


class InvalidAIResponse(Exception):
    pass


def require_live_key() -> str:
    secret = settings.openai_api_key
    key = secret.get_secret_value().strip() if secret else ""
    if not key:
        raise AIUnavailable
    return key


async def request_ai[T](
    operation: str, model: str,
    execute: Callable[[AsyncOpenAI, Callable[[int], None]], Awaitable[T]],
) -> T:
    started = monotonic()
    tokens = 0

    def record(amount: int) -> None:
        nonlocal tokens
        tokens += amount

    try:
        async with (
            asyncio.timeout(TIMEOUT_SECONDS),
            AsyncOpenAI(api_key=require_live_key(), timeout=TIMEOUT_SECONDS, max_retries=0) as client,
        ):
            for attempt in range(2):
                try:
                    return await execute(client, record)
                except (ValidationError, APIResponseValidationError, InvalidAIResponse):
                    if attempt:
                        raise InvalidAIResponse from None
                except APIConnectionError:
                    if attempt:
                        raise AIUnavailable from None
                except APIStatusError as error:
                    if attempt or (error.status_code != 429 and error.status_code < 500):
                        raise AIUnavailable from None
    except TimeoutError:
        raise AIUnavailable from None
    finally:
        log.info("%s model=%s duration_ms=%d tokens=%d", operation, model, (monotonic() - started) * 1000, tokens)
    raise InvalidAIResponse


async def structured[Schema: BaseModel](
    operation: str, schema: type[Schema], prompt: str, data: dict, question: dict,
    validate: Callable[[Schema], bool] | None = None,
) -> Schema:
    model = settings.openai_model
    options = {"reasoning": {"effort": "none"}} if model == "gpt-6-luna" else {}

    async def execute(client: AsyncOpenAI, record: Callable[[int], None]) -> Schema:
        response = await client.responses.parse(
            model=model,
            input=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                {"role": "user", "content": json.dumps(question, ensure_ascii=False)},
            ],
            text_format=schema, max_output_tokens=MAX_OUTPUT_TOKENS, store=False, **options,
        )
        if response.usage:
            record(response.usage.total_tokens)
        result = response.output_parsed
        if result is None or (validate is not None and not validate(result)):
            raise InvalidAIResponse
        return result

    return await request_ai(operation, model, execute)

import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from fastapi.security import HTTPAuthorizationCredentials

from app.dependencies import (
    get_current_user,
    bearer_scheme
)

from app.models import User

from app.schemas.agent import (
    ChatRequest,
    ChatResponse
)

from app.agent.genie import run_agent
from app.agent.llm_provider import rate_limit_error, rate_limit_detail

import asyncio
from contextlib import suppress
from types import SimpleNamespace
from fastapi.responses import StreamingResponse
from app.agent.genie import encode_sse
logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/agent",
    tags=["Genie"]
)


@router.post(
    "/chat",
    response_model=ChatResponse
)
async def chat(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    )
):

    try:

        return await run_agent(
            user=user,
            token=credentials.credentials,
            message=request.message,
            conversation_id=request.conversation_id
        )

    except Exception as exc:

        limit = rate_limit_error(exc)
        if limit is not None:
            logger.warning(
                "Genie provider rate limited; retry after %s seconds",
                limit.retry_after
            )
            raise HTTPException(
                status_code=429,
                detail=rate_limit_detail(limit),
                headers={"Retry-After": str(limit.retry_after)}
            ) from None

        logger.exception("Genie request failed")

        raise HTTPException(
            status_code=502,
            detail="Genie could not complete your request"
        )


@router.post("/chat/stream")
async def stream_chat(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    )
):

    token = credentials.credentials

    profile = SimpleNamespace(
        id=user.id,
        diet=user.diet,
        allergens=list(user.allergens),
        city=user.city,
        budget=user.budget
    )

    async def event_generator():

        queue = asyncio.Queue()

        async def publish(event, data):

            await queue.put(
                (event, data)
            )

        async def produce():

            try:

                response = await run_agent(
                    user=profile,
                    token=token,
                    message=request.message,
                    conversation_id=request.conversation_id,
                    event_sink=publish
                )

                await publish(
                    "final",
                    response.model_dump(
                        mode="json",
                        exclude={"tool_calls"}
                    )
                )

            except asyncio.CancelledError:
                raise

            except Exception as exc:

                limit = rate_limit_error(exc)
                if limit is not None:
                    logger.warning(
                        "Genie streaming provider rate limited; retry after %s seconds",
                        limit.retry_after
                    )
                    # SSE headers have already been sent. Report 429 in the
                    # error event, not as a second HTTP response.
                    await publish(
                        "error",
                        {"status_code": 429, **rate_limit_detail(limit)}
                    )
                else:
                    logger.exception("Genie streaming request failed")
                    await publish(
                        "error",
                        {"message": "Genie could not complete your request"}
                    )

            finally:

                await publish("done", {})

        agent_task = asyncio.create_task(
            produce()
        )

        try:

            while True:

                try:

                    event, data = await asyncio.wait_for(
                        queue.get(),
                        timeout=15
                    )

                except asyncio.TimeoutError:

                    yield ": keepalive\n\n"

                    continue

                yield encode_sse(event, data)

                if event == "done":
                    break

        finally:

            if not agent_task.done():
                agent_task.cancel()

            with suppress(asyncio.CancelledError):
                await agent_task

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no"
        }
    )

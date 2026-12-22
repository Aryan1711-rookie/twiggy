from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


class ToolTrace(BaseModel):
    tool: str
    arguments: dict
    result: dict
    latency_ms: float


class ChatResponse(BaseModel):
    conversation_id: UUID
    reply: str
    cart: dict | None = None
    order: dict | None = None
    awaiting_confirmation: bool
    tool_calls: list[ToolTrace]
    prompt_tokens: int = 0
    completion_tokens: int = 0

    # Additive fields; existing clients can continue using the original contract.
    model_usage: dict[str, dict[str, int]] = Field(default_factory=dict)
    recommendations: list[dict] = Field(default_factory=list)

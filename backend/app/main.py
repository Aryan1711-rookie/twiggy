import asyncio

from contextlib import (
    asynccontextmanager,
    suppress
)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.deployment import frontend_origins

from app.database import engine

from app.api.auth import router as auth_router
from app.api.eval import router as eval_router
from app.api.restaurants import router as restaurant_router
from app.api.cart import router as cart_router
from app.api.orders import router as order_router

from app.simulator.order_simulator import simulate_orders
from app.mcp.server import mcp, mcp_http_app
from app.api.agent import router as agent_router
from app.api.group import router as group_router
@asynccontextmanager
async def lifespan(app: FastAPI):

    async with mcp.session_manager.run():

        simulator_task = asyncio.create_task(
            simulate_orders()
        )

        try:
            yield

        finally:

            simulator_task.cancel()

            with suppress(asyncio.CancelledError):
                await simulator_task

    await engine.dispose()


app = FastAPI(
    title="Twiggy Commerce API",
    description="Backend services for Twiggy Genie",
    version="1.0.0",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    expose_headers=["Retry-After"],
)

app.include_router(auth_router)
app.include_router(eval_router)
app.include_router(restaurant_router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(agent_router)
app.include_router(group_router)

@app.get("/")
async def root():

    return {
        "message": "Welcome to Twiggy Commerce API"
    }


@app.get("/health")
async def health():

    return {
        "status": "healthy",
        "service": "twiggy-commerce"
    }

from app.api.groq_voice import router as groq_voice_router
app.include_router(groq_voice_router)

app.mount("/", mcp_http_app)
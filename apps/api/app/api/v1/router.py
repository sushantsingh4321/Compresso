from fastapi import APIRouter

from app.api.v1 import health
from app.modules.auth.router import router as auth_router
from app.modules.history.router import router as history_router
from app.modules.optimization.router import router as optimization_router
from app.modules.pricing.router import router as pricing_router
from app.modules.tokenization.router import router as tokenization_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth_router)
api_router.include_router(tokenization_router)
api_router.include_router(optimization_router)
api_router.include_router(pricing_router)
api_router.include_router(history_router)

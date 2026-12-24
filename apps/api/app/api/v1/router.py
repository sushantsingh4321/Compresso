from fastapi import APIRouter

from app.api.v1 import health
from app.core.config import API_V1_PREFIX
from app.modules.account.router import router as account_router
from app.modules.admin.router import router as admin_router
from app.modules.auth.oauth_router import router as oauth_router
from app.modules.auth.router import router as auth_router
from app.modules.beta.router import router as beta_router
from app.modules.credentials.router import router as credentials_router
from app.modules.developer.router import router as developer_router
from app.modules.documents.router import router as documents_router
from app.modules.history.router import router as history_router
from app.modules.ops.router import router as ops_router
from app.modules.optimization.router import router as optimization_router
from app.modules.plans.router import router as plans_router
from app.modules.pricing.router import router as pricing_router
from app.modules.projects.router import router as projects_router
from app.modules.tokenization.router import router as tokenization_router

api_router = APIRouter(prefix=API_V1_PREFIX)
api_router.include_router(health.router)
api_router.include_router(auth_router)
api_router.include_router(oauth_router)
api_router.include_router(tokenization_router)
api_router.include_router(optimization_router)
api_router.include_router(pricing_router)
api_router.include_router(history_router)
api_router.include_router(documents_router)
api_router.include_router(projects_router)
api_router.include_router(account_router)
api_router.include_router(developer_router)
api_router.include_router(plans_router)
api_router.include_router(admin_router)
api_router.include_router(credentials_router)
api_router.include_router(beta_router)
api_router.include_router(ops_router)

from fastapi import APIRouter

from app.api.routes import (
    auth,
    companies,
    requirements,
    recruiters,
    candidates,
    interviews,
    metrics,
    users,
    ai_tools,
    bulk_upload,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(companies.router, prefix="/companies", tags=["companies"])
api_router.include_router(requirements.router, prefix="/requirements", tags=["requirements"])
api_router.include_router(recruiters.router, prefix="/recruiters", tags=["recruiters"])
api_router.include_router(candidates.router, prefix="/candidates", tags=["candidates"])
api_router.include_router(interviews.router, prefix="/interviews", tags=["interviews"])
api_router.include_router(metrics.router, prefix="/metrics", tags=["metrics"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(ai_tools.router, prefix="/ai-tools", tags=["AI Tools"])
api_router.include_router(bulk_upload.router, prefix="/ai-tools", tags=["Bulk Upload"])

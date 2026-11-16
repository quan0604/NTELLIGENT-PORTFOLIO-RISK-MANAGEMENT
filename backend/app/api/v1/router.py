"""Gom router của /api/v1. Chỉ gồm các thao tác T05. Endpoint T08 trở đi thêm sau."""

from fastapi import APIRouter

from app.api.v1 import auth, portfolios, profile

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(portfolios.router)

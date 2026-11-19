"""Gom router của /api/v1. T05: auth, profile, portfolios. T08: assets, transactions (giao dịch và nắm giữ)."""

from fastapi import APIRouter

from app.api.v1 import assets, auth, portfolios, profile, transactions

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(portfolios.router)
api_router.include_router(assets.router)
api_router.include_router(transactions.router)

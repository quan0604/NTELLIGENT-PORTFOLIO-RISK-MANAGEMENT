"""Gom router của /api/v1. T05: auth, profile, portfolios. T08: assets, transactions (giao dịch và nắm giữ). T11: analytics, prices. T14: risk, admin tài khoản/nhật ký."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ai_chat,
    alerts,
    assistant,
    analytics,
    assets,
    auth,
    benchmarks,
    economic,
    drawings,
    imports,
    instruments,
    price_alerts,
    market,
    markets,
    paper_groups,
    paper_orders,
    phone_auth,
    portfolios,
    reports,
    profile,
    risk,
    stream,
    transactions,
    user_scripts,
    watchlists,
    what_if,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(phone_auth.router)
api_router.include_router(profile.router)
api_router.include_router(portfolios.router)
api_router.include_router(assets.router)
api_router.include_router(transactions.router)
api_router.include_router(analytics.router)
api_router.include_router(risk.router)
api_router.include_router(analytics.prices_router)
api_router.include_router(admin.router)
api_router.include_router(markets.router)
api_router.include_router(market.router)
api_router.include_router(economic.router)
api_router.include_router(benchmarks.router)
api_router.include_router(watchlists.router)
api_router.include_router(imports.router)
api_router.include_router(instruments.router)
api_router.include_router(drawings.router)
api_router.include_router(user_scripts.router)
api_router.include_router(price_alerts.router)
api_router.include_router(stream.router)
api_router.include_router(alerts.router)
api_router.include_router(paper_groups.router)
api_router.include_router(paper_orders.router)
api_router.include_router(reports.router)
api_router.include_router(assistant.router)
api_router.include_router(ai_chat.router)
api_router.include_router(what_if.router)

"""Unified /api/v1/ router aggregation."""

from fastapi import APIRouter

from app.api.v1 import (
    auth,
    baskets,
    coverage,
    evidence,
    geo,
    governance,
    graph,
    intelligence,
    order_estimation,
    overview,
    panel_and_custodian,
    promotions,
    reports,
    restaurants,
    social,
    strategy,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(overview.router)
api_router.include_router(baskets.router)
api_router.include_router(coverage.router)
api_router.include_router(promotions.router)
api_router.include_router(strategy.router)
api_router.include_router(evidence.router)
api_router.include_router(reports.router)
api_router.include_router(graph.router)
api_router.include_router(geo.router)
api_router.include_router(intelligence.router)
api_router.include_router(social.router)
api_router.include_router(restaurants.router)
api_router.include_router(panel_and_custodian.router)
api_router.include_router(order_estimation.router)
api_router.include_router(governance.router)

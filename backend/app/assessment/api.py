"""Aggregated FastAPI router for the Assessment (AMIP) feature package."""

from __future__ import annotations

from fastapi import APIRouter

from app.assessment.routes_assessment import router as assessment_router
from app.assessment.routes_core import router as core_router
from app.assessment.routes_discovery import router as discovery_router

router = APIRouter()
router.include_router(core_router)
router.include_router(discovery_router)
router.include_router(assessment_router)

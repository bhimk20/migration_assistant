import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.assessment.api import router as assessment_router
from app.assessment.seed import seed_demo
from app.dependency.api import router as dependency_router
from app.estimator.api import router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await seed_demo()
    yield


app = FastAPI(title="Migration Assistant", lifespan=lifespan)

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(dependency_router)
app.include_router(assessment_router)

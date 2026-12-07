import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.dependency.api import router as dependency_router
from app.estimator.api import router

app = FastAPI(title="Migration Assistant")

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

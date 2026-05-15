import sys
print(">>> BACKEND ATTEMPTING TO START <<<", flush=True)
"""FastAPI 应用入口"""
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.api.auth import router as auth_router
from app.api.tasks import router as tasks_router
from app.api.delivery import router as delivery_router
from app.api.export import router as export_router
from app.api.settings import router as settings_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="发货清单智能识别对比平台", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(tasks_router)
app.include_router(delivery_router)
app.include_router(export_router)
app.include_router(settings_router)


@app.get("/")
async def root():
    return {"message": "发货清单智能识别对比平台 API"}


@app.get("/health")
async def health():
    return {"status": "ok"}

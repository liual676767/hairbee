"""API v1 路由汇总。"""
from fastapi import APIRouter

from app.api.v1 import web_overview
from app.api.v1.endpoints import admin, auth, meta, users

api_router = APIRouter()
api_router.include_router(meta.router)
api_router.include_router(meta.demo_router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin.router)
# Round 2 / Agent A：Web remote 模式聚合端点（/api/v1/home/overview、/api/v1/questionnaire）
api_router.include_router(web_overview.router)

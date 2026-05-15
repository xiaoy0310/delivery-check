"""认证相关API"""

import time
from collections import defaultdict
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db, User
from app.auth import hash_password, verify_password, create_token

router = APIRouter(prefix="/api/v1/auth", tags=["认证"])

# 注册限流：每IP每小时最多5次
_register_attempts: dict[str, list[float]] = defaultdict(list)
_rate_lock = Lock()
_RATE_LIMIT = 5
_RATE_WINDOW = 3600  # 1小时


def _check_rate_limit(ip: str):
    now = time.time()
    with _rate_lock:
        attempts = _register_attempts[ip]
        # 清理过期记录
        _register_attempts[ip] = [t for t in attempts if now - t < _RATE_WINDOW]
        if len(_register_attempts[ip]) >= _RATE_LIMIT:
            raise HTTPException(status_code=429, detail="注册请求过于频繁，请稍后再试")
        _register_attempts[ip].append(now)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)


class TokenResponse(BaseModel):
    token: str
    username: str
    is_admin: bool = False


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return TokenResponse(token=create_token(user.username), username=user.username, is_admin=user.is_admin)


@router.post("/register", response_model=TokenResponse)
def register(req: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    _check_rate_limit(request.client.host)
    existing = db.query(User).filter(User.username == req.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    # 第一个注册的用户自动成为管理员
    is_first_user = db.query(User).count() == 0
    user = User(username=req.username, password_hash=hash_password(req.password), is_admin=is_first_user)
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(token=create_token(user.username), username=user.username, is_admin=user.is_admin)

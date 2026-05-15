"""外部系统API：API Key认证，接收单号列表创建任务"""

import json
import secrets
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db, Task, Result, Setting, AccessToken
from app.config import settings
from app.celery_app import process_delivery_no_task

router = APIRouter(prefix="/api/v1/delivery", tags=["外部系统"])


class DeliveryCheckRequest(BaseModel):
    delivery_nos: list[str]
    access_key: str  # 第三方凭证


class DeliveryCheckResponse(BaseModel):
    task_id: int
    status: str
    message: str
    result_url: str


def verify_api_key(x_api_key: str = Header(...)):
    """验证外部系统API Key"""
    if x_api_key != settings.external_api_key:
        raise HTTPException(status_code=401, detail="API Key无效")
    return x_api_key


def _verify_access_key(access_key: str, db: Session) -> bool:
    """验证第三方 access_key 是否正确"""
    setting = db.query(Setting).filter(Setting.key == "external_access_key").first()
    if not setting or not setting.value:
        return False
    return setting.value == access_key


def _create_access_token(task_id: int, db: Session) -> str:
    """生成临时访问 token 并存入数据库"""
    ttl_setting = db.query(Setting).filter(Setting.key == "external_access_ttl_hours").first()
    ttl_hours = int(ttl_setting.value) if ttl_setting and ttl_setting.value else 24
    token = secrets.token_urlsafe(32)
    at = AccessToken(
        token=token,
        task_id=task_id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=ttl_hours),
    )
    db.add(at)
    return token


@router.post("/check", response_model=DeliveryCheckResponse)
def check_delivery(
    req: DeliveryCheckRequest,
    api_key: str = Depends(verify_api_key),
    db: Session = Depends(get_db),
):
    """外部系统调用：传入单号列表，创建对比任务"""
    if not req.delivery_nos:
        raise HTTPException(status_code=400, detail="单号列表不能为空")

    # 验证第三方 access_key
    if not _verify_access_key(req.access_key, db):
        raise HTTPException(status_code=403, detail="access_key 无效或未配置")

    # 限制单次最多50个单号
    if len(req.delivery_nos) > 50:
        raise HTTPException(status_code=400, detail="单次最多50个单号")

    task = Task(
        task_type="single",
        status="pending",
        trigger_source="api",
        input_params=json.dumps({"delivery_nos": req.delivery_nos}, ensure_ascii=False),
        total_files=len(req.delivery_nos),
        processed_files=0,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # 投递Celery任务
    for delivery_no in req.delivery_nos:
        process_delivery_no_task.delay(delivery_no, task.id)

    # 生成临时 token 并拼接到 result_url
    access_token = _create_access_token(task.id, db)
    db.commit()

    return DeliveryCheckResponse(
        task_id=task.id,
        status="pending",
        message=f"已创建任务，共{len(req.delivery_nos)}个单号",
        result_url=f"{settings.frontend_base_url}/tasks/{task.id}?key={access_token}",
    )

"""管理设置API"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db, Setting, User
from app.auth import get_current_admin

router = APIRouter(prefix="/api/v1/settings", tags=["管理设置"])


class SettingResponse(BaseModel):
    key: str
    value: str
    description: str

    class Config:
        from_attributes = True


class SettingUpdateRequest(BaseModel):
    value: str


@router.get("", response_model=list[SettingResponse])
def list_settings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_admin),
):
    """获取所有设置项（需管理员权限）"""
    return db.query(Setting).all()


@router.put("/{key}", response_model=SettingResponse)
def update_setting(
    key: str,
    req: SettingUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_admin),
):
    """更新单个设置项（需管理员权限）"""
    setting = db.query(Setting).filter(Setting.key == key).first()
    if not setting:
        raise HTTPException(status_code=404, detail=f"设置项不存在: {key}")

    # 数值型配置校验
    if key in ("max_upload_files", "max_upload_size_mb"):
        try:
            val = int(req.value)
            if val <= 0:
                raise ValueError
        except ValueError:
            raise HTTPException(status_code=400, detail=f"{key} 必须为正整数")

    if key == "external_access_ttl_hours":
        try:
            val = int(req.value)
            if val < 0:
                raise ValueError
        except ValueError:
            raise HTTPException(status_code=400, detail="有效时长必须为非负整数（小时），0表示不免登录")

    # 日期型配置校验
    if key == "api_key_expires_at":
        val = req.value.strip()
        if val:
            try:
                datetime.strptime(val, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail="日期格式错误，请使用 YYYY-MM-DD 格式")

    setting.value = req.value
    db.commit()
    db.refresh(setting)
    return setting

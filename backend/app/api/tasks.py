"""任务管理API"""

import json
import os
import shutil
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

import secrets

from app.database import get_db, Task, Result, User, Setting, AccessToken
from app.auth import get_current_user, get_optional_user
from app.config import settings
from app.services.file_processor import scan_files, SUPPORTED_EXTENSIONS
from app.celery_app import process_file_task, process_delivery_no_task

router = APIRouter(prefix="/api/v1/tasks", tags=["任务管理"])


def verify_access_token(key: str, task_id: int, db: Session) -> bool:
    """验证临时访问 token 是否有效（匹配 task_id 且未过期）"""
    at = db.query(AccessToken).filter(AccessToken.token == key, AccessToken.task_id == task_id).first()
    if not at:
        return False
    # SQLite 存储的是 offset-naive datetime，统一用 naive UTC 比较
    now = datetime.utcnow()
    expires = at.expires_at.replace(tzinfo=None) if at.expires_at.tzinfo else at.expires_at
    return now <= expires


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


class BatchTaskRequest(BaseModel):
    folder_path: str


class DeliveryNoRequest(BaseModel):
    delivery_no: str
    access_key: str | None = None  # 第三方凭证（可选，传了则生成临时 token）


class DeliveryNoResponse(BaseModel):
    task_id: int
    result_url: str


class TaskResponse(BaseModel):
    id: int
    task_type: str
    status: str
    trigger_source: str
    total_files: int
    processed_files: int
    error_message: str | None
    created_at: datetime | None
    completed_at: datetime | None

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[TaskResponse]


@router.post("/batch", response_model=TaskResponse)
def create_batch_task(
    req: BatchTaskRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """创建批量处理任务"""
    folder_path = os.path.normpath(req.folder_path)
    upload_root = os.path.normpath(settings.upload_folder)
    if not folder_path.startswith(upload_root):
        raise HTTPException(status_code=400, detail=f"文件夹必须在允许的目录下: {upload_root}")
    if not os.path.isdir(folder_path):
        raise HTTPException(status_code=400, detail=f"文件夹不存在: {folder_path}")

    files = scan_files(folder_path)
    if not files:
        raise HTTPException(status_code=400, detail="文件夹中没有可处理的文件")

    task = Task(
        task_type="batch",
        status="pending",
        trigger_source="web",
        input_params=json.dumps({"folder_path": folder_path}, ensure_ascii=False),
        total_files=len(files),
        processed_files=0,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # 逐个投递Celery子任务
    for file_path in files:
        process_file_task.delay(file_path, task.id)

    return task


@router.post("/upload", response_model=TaskResponse)
async def create_upload_task(
    files: list[UploadFile] = File(..., description="上传的文件列表"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """通过文件上传创建批量处理任务"""
    # 从数据库读取可配置的限制
    max_files_setting = db.query(Setting).filter(Setting.key == "max_upload_files").first()
    max_size_setting = db.query(Setting).filter(Setting.key == "max_upload_size_mb").first()
    max_files = int(max_files_setting.value) if max_files_setting else settings.max_upload_files
    max_size_mb = int(max_size_setting.value) if max_size_setting else settings.max_upload_size_mb

    # 校验文件数量
    if len(files) == 0:
        raise HTTPException(status_code=400, detail="请至少上传一个文件")
    if len(files) > max_files:
        raise HTTPException(status_code=400, detail=f"单次最多上传{max_files}个文件")

    # 校验文件格式和大小
    max_size_bytes = max_size_mb * 1024 * 1024
    valid_files = []
    for f in files:
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"不支持的文件格式: {f.filename}")
        valid_files.append(f)

    # 创建任务记录（先提交以获取 task_id）
    task = Task(
        task_type="batch",
        status="pending",
        trigger_source="web_upload",
        input_params=json.dumps({"upload": True, "file_count": len(files)}, ensure_ascii=False),
        total_files=len(files),
        processed_files=0,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # 创建任务专属上传目录并保存文件
    task_dir = os.path.join(settings.upload_temp_dir, str(task.id))
    os.makedirs(task_dir, exist_ok=True)

    saved_paths = []
    try:
        for f in valid_files:
            # 校验大小（读取内容）
            content = await f.read()
            if len(content) > max_size_bytes:
                raise HTTPException(status_code=400, detail=f"文件过大: {f.filename}（最大{max_size_mb}MB）")
            file_path = os.path.join(task_dir, f.filename)
            with open(file_path, "wb") as out:
                out.write(content)
            saved_paths.append(file_path)
    except HTTPException:
        # 清理已保存的文件和目录
        shutil.rmtree(task_dir, ignore_errors=True)
        db.delete(task)
        db.commit()
        raise

    # 逐个投递 Celery 子任务
    for file_path in saved_paths:
        process_file_task.delay(file_path, task.id)

    return task


@router.post("/check-delivery", response_model=DeliveryNoResponse)
def check_delivery_by_no(
    req: DeliveryNoRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """通过单号创建对比任务，返回结果页面URL"""
    delivery_no = req.delivery_no.strip().upper()
    if not delivery_no:
        raise HTTPException(status_code=400, detail="单号不能为空")

    task = Task(
        task_type="single",
        status="pending",
        trigger_source="web",
        input_params=json.dumps({"delivery_no": delivery_no}, ensure_ascii=False),
        total_files=1,
        processed_files=0,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    process_delivery_no_task.delay(delivery_no, task.id)

    # 如果传了 access_key，验证后生成临时 token
    key_param = ""
    if req.access_key:
        setting = db.query(Setting).filter(Setting.key == "external_access_key").first()
        if setting and setting.value == req.access_key:
            access_token = _create_access_token(task.id, db)
            db.commit()
            key_param = f"?key={access_token}"

    return DeliveryNoResponse(
        task_id=task.id,
        result_url=f"{settings.frontend_base_url}/tasks/{task.id}{key_param}",
    )


@router.post("/{task_id}/stop")
def stop_task(
    task_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """停止任务（仅对pending/processing状态有效）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status not in ("pending", "processing"):
        raise HTTPException(status_code=400, detail=f"任务状态为 {task.status}，无法停止")
    task.status = "stopped"
    task.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"detail": "任务已停止"}


@router.get("", response_model=TaskListResponse)
def list_tasks(
    status: str | None = Query(None, description="按状态筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """查询任务列表"""
    query = db.query(Task)
    if status:
        query = query.filter(Task.status == status)
    total = query.count()
    items = query.order_by(Task.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return TaskListResponse(total=total, page=page, page_size=page_size, items=items)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    key: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    """获取任务详情（支持临时 token 免登录）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    # 有临时 token 且验证通过 → 免登录
    if key and verify_access_token(key, task_id, db):
        return task
    # 无 token 或 token 无效 → 要求登录
    if not user:
        raise HTTPException(status_code=401, detail="需要登录或有效的访问凭证")
    return task


@router.get("/{task_id}/images/{delivery_no}/{filename}")
def get_task_image(
    task_id: int,
    delivery_no: str,
    filename: str,
    key: str | None = Query(None),
    token: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    """返回任务的原始单据图片（支持 key 免登录 或 JWT token 查询参数）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    # 验证访问权限：外部 key > JWT header > JWT query param
    if key and verify_access_token(key, task_id, db):
        pass
    elif user:
        pass
    elif token:
        # <img> 标签无法携带 Authorization 头，支持 token 查询参数
        from app.auth import decode_token
        try:
            decode_token(token)
        except HTTPException:
            raise HTTPException(status_code=401, detail="token无效或已过期")
    else:
        raise HTTPException(status_code=401, detail="需要登录或有效的访问凭证")

    # 安全检查：防止路径遍历
    if ".." in delivery_no or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="无效的文件路径")

    file_path = os.path.join(settings.image_storage_path, str(task_id), delivery_no, filename)
    file_path = os.path.normpath(file_path)

    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="图片不存在")

    return FileResponse(file_path, media_type="image/jpeg")


@router.get("/{task_id}/results")
def get_task_results(
    task_id: int,
    key: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    """获取任务的全部对比结果（支持临时 token 免登录）"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    # 有临时 token 且验证通过 → 免登录
    if key and verify_access_token(key, task_id, db):
        pass
    elif not user:
        raise HTTPException(status_code=401, detail="需要登录或有效的访问凭证")

    results = db.query(Result).filter(Result.task_id == task_id).all()
    return [
        {
            "id": r.id,
            "file_name": r.file_name,
            "delivery_no": r.delivery_no,
            "detail_data": json.loads(r.detail_data) if r.detail_data else [],
            "summary_data": json.loads(r.summary_data) if r.summary_data else {},
            "total_data": json.loads(r.total_data) if r.total_data else {},
            "image_paths": json.loads(r.image_paths) if r.image_paths else [],
            "created_at": r.created_at,
        }
        for r in results
    ]

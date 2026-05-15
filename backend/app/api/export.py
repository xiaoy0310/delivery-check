"""Excel导出API"""

import json
import os
import shutil
import tempfile

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db, Result, User
from app.auth import get_current_user
from app.services.exporter import export_to_excel

router = APIRouter(prefix="/api/v1/results", tags=["导出"])


def _cleanup_temp_dir(path: str):
    """清理临时目录"""
    dir_path = os.path.dirname(path)
    if os.path.exists(dir_path):
        shutil.rmtree(dir_path, ignore_errors=True)


@router.get("/{result_id}/export")
def export_result(
    result_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """导出指定结果为Excel文件"""
    result = db.query(Result).filter(Result.id == result_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="结果不存在")

    detail_data = json.loads(result.detail_data) if result.detail_data else []

    output_dir = tempfile.mkdtemp()
    output_path = os.path.join(output_dir, f"发货单比对报告_{result.delivery_no or result.id}.xlsx")
    export_to_excel(detail_data, output_path)

    background_tasks.add_task(_cleanup_temp_dir, output_path)

    return FileResponse(
        path=output_path,
        filename=f"发货单比对报告_{result.delivery_no or result.id}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.get("/task/{task_id}/export")
def export_task_results(
    task_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """导出任务的全部结果为Excel文件"""
    results = db.query(Result).filter(Result.task_id == task_id).all()
    if not results:
        raise HTTPException(status_code=404, detail="该任务没有结果")

    all_details = []
    for r in results:
        details = json.loads(r.detail_data) if r.detail_data else []
        for d in details:
            d["单据号"] = r.delivery_no or ""
        all_details.extend(details)

    output_dir = tempfile.mkdtemp()
    output_path = os.path.join(output_dir, f"发货单比对报告_任务{task_id}.xlsx")
    export_to_excel(all_details, output_path)

    background_tasks.add_task(_cleanup_temp_dir, output_path)

    return FileResponse(
        path=output_path,
        filename=f"发货单比对报告_任务{task_id}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

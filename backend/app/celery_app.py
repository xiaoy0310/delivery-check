"""Celery 配置和任务定义"""

import json
import os
from datetime import datetime, timezone

from celery import Celery
from sqlalchemy import update

from app.config import settings
from app.services.file_processor import save_images_to_disk

celery = Celery(
    "delivery_check",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
)


def _get_db_session():
    """获取数据库会话（Celery worker中使用）"""
    from app.database import SessionLocal
    return SessionLocal()


def _update_progress(db, task_id: int):
    """原子更新进度并检查是否完成"""
    from app.database import Task
    db.execute(
        update(Task)
        .where(Task.id == task_id)
        .values(processed_files=Task.processed_files + 1)
    )
    db.commit()
    # 检查是否全部完成
    task = db.query(Task).filter(Task.id == task_id).first()
    if task and task.processed_files >= task.total_files and task.status != "failed":
        task.status = "completed"
        task.completed_at = datetime.now(timezone.utc)
        db.commit()


@celery.task(name="process_file_task", bind=True)
def process_file_task(self, file_path: str, task_id: int):
    """处理单个文件：提取单号→查询→OCR→对比→写入results表"""
    from app.database import Task, Result
    from app.services.file_processor import get_file_base64_list
    from app.services.delivery_query import extract_delivery_no_from_filename, query_delivery, extract_api_items
    from app.services.ocr import recognize_with_glm
    from app.services.comparator import compare_items, merge_items, filter_attachment_rows

    db = _get_db_session()
    try:
        # 更新任务状态为处理中
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "skipped", "error": "任务不存在"}
        if task.status == "stopped":
            return {"status": "skipped", "file_name": os.path.basename(file_path)}
        if task.status == "pending":
            task.status = "processing"
            db.commit()

        file_name = os.path.basename(file_path)
        delivery_no = extract_delivery_no_from_filename(file_name)

        # 查询接口数据
        api_items = []
        if delivery_no:
            api_data = query_delivery(settings.account, settings.secret, delivery_no)
            api_items = extract_api_items(api_data)

        # OCR识别（失败时降级：仅用接口数据）
        ai_items = []
        carrier = ""
        ocr_error = None
        try:
            image_list = get_file_base64_list(file_path)
            ocr_result = recognize_with_glm(settings.api_key, image_list)
            ai_items = ocr_result.get("明细项", [])
            carrier = ocr_result.get("承运单位", "")
        except Exception as e:
            ocr_error = str(e)

        # 合并同品号（I3: AI和API两边都合并）
        ai_items = merge_items(ai_items)
        api_items = merge_items(api_items)

        # 对比
        compare_result = compare_items(ai_items, api_items)
        compare_result = filter_attachment_rows(compare_result)

        # 存储原始单据图片
        image_paths = []
        try:
            img_dir = os.path.join(settings.image_storage_path, str(task_id), delivery_no or "unknown")
            image_paths = save_images_to_disk(file_path, img_dir)
        except Exception:
            pass

        # 写入结果
        result = Result(
            task_id=task_id,
            file_name=file_name,
            delivery_no=delivery_no,
            detail_data=json.dumps(compare_result, ensure_ascii=False),
            summary_data=json.dumps({
                "承运单位": carrier,
                "AI识别项数": len(ai_items),
                "接口项数": len(api_items),
                "匹配项数": len([r for r in compare_result if r.get("匹配状态") == "一致"]),
                "OCR错误": ocr_error,
            }, ensure_ascii=False),
            total_data=json.dumps({
                "单据号": delivery_no,
                "AI总数": sum(item.get("数量", 0) for item in ai_items),
                "接口总数": sum(item.get("数量", 0) for item in api_items),
            }, ensure_ascii=False),
            image_paths=json.dumps(image_paths, ensure_ascii=False),
        )
        db.add(result)
        db.commit()

        # 原子更新进度
        _update_progress(db, task_id)

        return {"status": "success", "file_name": file_name, "delivery_no": delivery_no}

    except Exception as e:
        # 写入错误结果，不标记任务为failed
        try:
            error_result = Result(
                task_id=task_id,
                file_name=os.path.basename(file_path),
                delivery_no="",
                detail_data=json.dumps([], ensure_ascii=False),
                summary_data=json.dumps({"错误": str(e)}, ensure_ascii=False),
                total_data=json.dumps({}, ensure_ascii=False),
                image_paths=json.dumps([], ensure_ascii=False),
            )
            db.add(error_result)
            db.commit()
            _update_progress(db, task_id)
        except Exception:
            pass
        return {"status": "error", "error": str(e)}
    finally:
        db.close()
        # 清理上传的临时文件
        upload_dir = os.path.normpath(settings.upload_temp_dir)
        if os.path.normpath(file_path).startswith(upload_dir):
            try:
                os.remove(file_path)
            except OSError:
                pass


@celery.task(name="process_delivery_no_task", bind=True)
def process_delivery_no_task(self, delivery_no: str, task_id: int):
    """处理单个单号：查询接口→下载PDF→OCR→对比→写入results表"""
    from app.database import Task, Result
    from app.services.delivery_query import query_delivery, extract_api_items, extract_pdf_url, download_pdf
    from app.services.file_processor import get_file_base64_list
    from app.services.ocr import recognize_with_glm
    from app.services.comparator import compare_items, merge_items, filter_attachment_rows

    db = _get_db_session()
    temp_pdf = None
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if task and task.status == "pending":
            task.status = "processing"
            db.commit()

        # 查询接口
        api_data = query_delivery(settings.account, settings.secret, delivery_no)
        api_items = extract_api_items(api_data)
        api_items = merge_items(api_items)

        # 尝试从API响应中提取PDF下载地址并OCR
        ai_items = []
        carrier = ""
        ocr_error = None
        temp_pdf = None
        pdf_url = extract_pdf_url(api_data)
        print(f"  [调试] PDF URL: '{pdf_url}'", flush=True)
        if pdf_url:
            try:
                temp_pdf = download_pdf(pdf_url)
                image_list = get_file_base64_list(temp_pdf)
                ocr_result = recognize_with_glm(settings.api_key, image_list)
                ai_items = merge_items(ocr_result.get("明细项", []))
                carrier = ocr_result.get("承运单位", "")
            except Exception as e:
                ocr_error = str(e)
        else:
            ocr_error = "接口未返回PDF下载地址"

        compare_result = compare_items(ai_items, api_items)
        compare_result = filter_attachment_rows(compare_result)

        # 存储原始单据图片
        image_paths = []
        try:
            source_file = temp_pdf  # API 模式用下载的临时 PDF
            if source_file and os.path.exists(source_file):
                img_dir = os.path.join(settings.image_storage_path, str(task_id), delivery_no)
                image_paths = save_images_to_disk(source_file, img_dir)
        except Exception:
            pass

        result = Result(
            task_id=task_id,
            file_name=f"{delivery_no}.pdf",
            delivery_no=delivery_no,
            detail_data=json.dumps(compare_result, ensure_ascii=False),
            summary_data=json.dumps({
                "承运单位": carrier,
                "AI识别项数": len(ai_items),
                "接口项数": len(api_items),
                "匹配项数": len([r for r in compare_result if r.get("匹配状态") == "一致"]),
                "OCR错误": ocr_error,
            }, ensure_ascii=False),
            total_data=json.dumps({
                "单据号": delivery_no,
                "AI总数": sum(item.get("数量", 0) for item in ai_items),
                "接口总数": sum(item.get("数量", 0) for item in api_items),
            }, ensure_ascii=False),
            image_paths=json.dumps(image_paths, ensure_ascii=False),
        )
        db.add(result)
        db.commit()

        _update_progress(db, task_id)

        return {"status": "success", "delivery_no": delivery_no}

    except Exception as e:
        try:
            error_result = Result(
                task_id=task_id,
                file_name=f"{delivery_no}.pdf",
                delivery_no=delivery_no,
                detail_data=json.dumps([], ensure_ascii=False),
                summary_data=json.dumps({"错误": str(e)}, ensure_ascii=False),
                total_data=json.dumps({}, ensure_ascii=False),
                image_paths=json.dumps([], ensure_ascii=False),
            )
            db.add(error_result)
            db.commit()
            _update_progress(db, task_id)
        except Exception:
            pass
        return {"status": "error", "error": str(e)}
    finally:
        if temp_pdf and os.path.exists(temp_pdf):
            try:
                os.remove(temp_pdf)
            except OSError:
                pass
        db.close()

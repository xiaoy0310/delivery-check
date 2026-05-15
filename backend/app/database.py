"""数据库连接和ORM模型"""

import json
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey, inspect, text
from sqlalchemy.orm import sessionmaker, relationship, DeclarativeBase

from app.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False, "timeout": 30},
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI 依赖注入：获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_type = Column(String(10), nullable=False)  # batch / single
    status = Column(String(20), default="pending")  # pending/processing/completed/failed
    trigger_source = Column(String(10), default="web")  # web / api
    input_params = Column(Text)  # JSON: 文件夹路径或单号列表
    total_files = Column(Integer, default=0)
    processed_files = Column(Integer, default=0)
    error_message = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime)

    results = relationship("Result", back_populates="task")


class Result(Base):
    __tablename__ = "results"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    file_name = Column(String(255))
    delivery_no = Column(String(50))
    detail_data = Column(Text)   # JSON: 对比明细
    summary_data = Column(Text)  # JSON: 汇总统计
    total_data = Column(Text)    # JSON: 单据总数对比
    image_paths = Column(Text)   # JSON: ["page_1.jpg", "page_2.jpg"]
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    task = relationship("Task", back_populates="results")


class Setting(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value = Column(String(500), nullable=False)
    description = Column(String(255), default="")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class AccessToken(Base):
    """第三方临时访问 token"""
    __tablename__ = "access_tokens"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String(64), unique=True, nullable=False, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=False)


# 默认设置项
DEFAULT_SETTINGS = {
    "max_upload_files": {"value": "50", "description": "单次最大上传文件数"},
    "max_upload_size_mb": {"value": "20", "description": "单文件最大上传大小(MB)"},
    "api_key_expires_at": {"value": (datetime.now(timezone.utc).date() + timedelta(days=15)).isoformat(), "description": "API Key过期时间（YYYY-MM-DD），留空表示不过期"},
    "external_access_key": {"value": "", "description": "第三方访问凭证（为空则不启用免登录）"},
    "external_access_ttl_hours": {"value": "24", "description": "第三方访问有效时长（小时）"},
}


def init_db():
    """创建所有表并初始化默认设置"""
    Base.metadata.create_all(bind=engine)

    # SQLite 兼容：为已有表添加新列（create_all 不会加列）
    insp = inspect(engine)
    existing_cols = {c["name"] for c in insp.get_columns("results")}
    if "image_paths" not in existing_cols:
        with engine.connect() as conn:
            conn.execute(text("ALTER TABLE results ADD COLUMN image_paths TEXT"))
            conn.commit()

    # 初始化默认设置（如果不存在）
    db = SessionLocal()
    try:
        for key, info in DEFAULT_SETTINGS.items():
            if not db.query(Setting).filter(Setting.key == key).first():
                db.add(Setting(key=key, value=info["value"], description=info["description"]))
        db.commit()
    finally:
        db.close()

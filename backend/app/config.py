"""配置管理 — 从 .env 文件读取环境变量"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # 智谱GLM API
    api_key: str = ""

    # 外部系统API认证密钥（与GLM API Key独立）
    external_api_key: str = "change-this-external-key"

    # 简道云接口
    account: str = "taiyue"
    secret: str = "qmsjyfftaiyue"

    # JWT
    jwt_secret_key: str = "change-this-to-a-random-string"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24小时

    # 数据库
    database_url: str = "sqlite:///./data/delivery.db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # 文件存储
    upload_folder: str = "D:/delivery-files"

    # 上传配置
    upload_temp_dir: str = "./uploads"
    max_upload_files: int = 50
    max_upload_size_mb: int = 20

    # 图片存储路径
    image_storage_path: str = "./task_images"

    # 前端地址（用于拼接结果页面URL）
    frontend_base_url: str = "http://localhost:5173"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()

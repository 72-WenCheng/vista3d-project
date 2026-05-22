"""
应用配置
"""

from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """应用配置项"""
    
    # API 配置
    APP_NAME: str = "VISTA3D Medical Imaging API"
    DEBUG: bool = True
    
    # VISTA3D 配置
    NGC_API_KEY: str = os.getenv(
        "NGC_API_KEY", 
        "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"
    )
    
    # API 模式: "cloud" 使用 NVIDIA 云端, "local" 使用本地部署
    VISTA3D_MODE: str = os.getenv("VISTA3D_MODE", "cloud")
    
    # 云端 API 地址
    VISTA3D_CLOUD_URL: str = "https://health.api.nvidia.com/v1/medicalimaging/nvidia/vista-3d"
    
    # 本地推理地址:
    # - NIM: http://127.0.0.1:8000/v1/vista3d/inference
    # - 本机 infer_api 上传接口: http://127.0.0.1:9000/infer（需以 /infer 结尾）
    VISTA3D_LOCAL_URL: str = os.getenv("VISTA3D_LOCAL_URL", "http://localhost:8000/v1/vista3d/inference")
    
    @property
    def VISTA3D_API_URL(self) -> str:
        """根据模式返回对应的 API URL"""
        if self.VISTA3D_MODE == "local":
            return self.VISTA3D_LOCAL_URL
        return self.VISTA3D_CLOUD_URL
    
    # 文件存储
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    RESULTS_DIR: str = os.getenv("RESULTS_DIR", "./results")
    MAX_UPLOAD_SIZE: int = int(os.getenv("MAX_UPLOAD_SIZE", str(1024 * 1024 * 1024)))  # 默认 1GB
    
    # CORS
    CORS_ORIGINS: List[str] = ["*"]
    
    # 超时配置 (秒)
    # 分割链路默认放宽到 30 分钟，避免大体积文件被过早判定超时
    REQUEST_TIMEOUT: int = int(os.getenv("REQUEST_TIMEOUT", "1800"))
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

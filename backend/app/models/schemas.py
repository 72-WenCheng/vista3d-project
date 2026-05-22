"""
Pydantic 数据模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime


class ViewPlane(str, Enum):
    """视图平面"""
    AXIAL = "axial"         # 横断面
    CORONAL = "coronal"     # 冠状面
    SAGITTAL = "sagittal"   # 矢状面


class ExportFormat(str, Enum):
    """导出格式"""
    NIFTI = "nifti"   # .nii.gz
    NRRD = "nrrd"     # .nrrd
    STL = "stl"       # 3D 网格


class SegmentationMode(str, Enum):
    """分割模式"""
    AUTO = "auto"               # 自动分割所有器官
    CLASS_PROMPT = "class"      # 指定器官类别
    POINT_PROMPT = "point"      # 点击引导


# ==================== 请求模型 ====================

class UploadResponse(BaseModel):
    """上传响应"""
    volume_id: str = Field(..., description="体数据唯一标识")
    filename: str = Field(..., description="原始文件名")
    size_bytes: int = Field(..., description="文件大小")
    dimensions: List[int] = Field(..., description="体数据维度 [D, H, W]")
    spacing: List[float] = Field(..., description="体素间距 [z, y, x]")
    created_at: datetime = Field(default_factory=datetime.now)


class AutoSegmentRequest(BaseModel):
    """自动分割请求"""
    volume_id: str = Field(..., description="体数据ID")
    class_labels: Optional[List[int]] = Field(
        None, 
        description="指定器官标签列表，None表示分割所有"
    )


class InteractiveSegmentRequest(BaseModel):
    """交互式分割请求"""
    volume_id: str = Field(..., description="体数据ID")
    points: List[List[float]] = Field(
        ..., 
        description="点击坐标列表 [[x,y,z], ...]"
    )
    point_labels: List[int] = Field(
        ..., 
        description="点标签列表 (1=前景, 0=背景)"
    )
    existing_mask_id: Optional[str] = Field(
        None,
        description="已有分割结果ID，用于迭代优化"
    )


class SegmentationResponse(BaseModel):
    """分割响应"""
    mask_id: str = Field(..., description="分割结果ID")
    volume_id: str = Field(..., description="原始体数据ID")
    classes_found: List[Dict[str, Any]] = Field(..., description="检测到的类别")
    classes_missing: List[Dict[str, Any]] = Field(default=[], description="请求但未找到的类别")
    processing_time: float = Field(..., description="处理时间(秒)")
    created_at: datetime = Field(default_factory=datetime.now)


class SliceRequest(BaseModel):
    """切片请求"""
    volume_id: str = Field(..., description="体数据ID")
    plane: ViewPlane = Field(..., description="视图平面")
    slice_index: int = Field(..., description="切片索引")
    mask_id: Optional[str] = Field(None, description="叠加分割结果ID")
    window_center: Optional[float] = Field(None, description="窗位")
    window_width: Optional[float] = Field(None, description="窗宽")


class SliceResponse(BaseModel):
    """切片响应"""
    image_base64: str = Field(..., description="切片图像 Base64")
    mask_base64: Optional[str] = Field(None, description="分割蒙版 Base64")
    slice_index: int
    total_slices: int
    plane: ViewPlane


class VolumeInfoResponse(BaseModel):
    """体数据信息"""
    volume_id: str
    filename: str
    dimensions: List[int]
    spacing: List[float]
    origin: List[float]
    direction: List[List[float]]
    dtype: str
    min_value: float
    max_value: float
    has_segmentation: bool
    mask_ids: List[str]


class ExportRequest(BaseModel):
    """导出请求"""
    mask_id: str = Field(..., description="分割结果ID")
    format: ExportFormat = Field(..., description="导出格式")
    class_labels: Optional[List[int]] = Field(
        None,
        description="指定导出的类别，None表示全部"
    )


class ExportResponse(BaseModel):
    """导出响应"""
    download_url: str = Field(..., description="下载链接")
    filename: str
    format: ExportFormat
    size_bytes: int


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    detail: Optional[str] = None
    code: int

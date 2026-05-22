"""
NIfTI/NRRD 数据处理工具
"""

import numpy as np
import nibabel as nib
import nrrd
from typing import Tuple, Dict, Any, Optional
import os
import base64
from io import BytesIO
from PIL import Image


def load_nifti(file_path: str) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    加载 NIfTI 文件
    
    Returns:
        (volume_data, metadata)
    """
    img = nib.load(file_path)
    data = img.get_fdata()
    
    metadata = {
        "dimensions": list(data.shape),
        "spacing": list(img.header.get_zooms()),
        "affine": img.affine.tolist(),
        "dtype": str(data.dtype),
        "min_value": float(np.min(data)),
        "max_value": float(np.max(data))
    }
    
    return data, metadata


def load_nrrd(file_path: str) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    加载 NRRD 文件
    
    Returns:
        (volume_data, metadata)
    """
    data, header = nrrd.read(file_path)
    
    # 提取 spacing
    spacing = [1.0, 1.0, 1.0]
    if 'space directions' in header:
        directions = header['space directions']
        spacing = [np.linalg.norm(d) for d in directions if d is not None]
    elif 'spacings' in header:
        spacing = list(header['spacings'])
    
    metadata = {
        "dimensions": list(data.shape),
        "spacing": spacing,
        "dtype": str(data.dtype),
        "min_value": float(np.min(data)),
        "max_value": float(np.max(data)),
        "header": {k: str(v) for k, v in header.items()}
    }
    
    return data, metadata


def load_volume(file_path: str) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    自动识别并加载体数据文件
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext in ['.nii', '.gz']:
        return load_nifti(file_path)
    elif ext == '.nrrd':
        return load_nrrd(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")


def save_nifti(
    data: np.ndarray,
    output_path: str,
    affine: Optional[np.ndarray] = None,
    spacing: Optional[Tuple[float, float, float]] = None
):
    """
    保存为 NIfTI 格式
    """
    if affine is None:
        affine = np.eye(4)
        if spacing:
            affine[0, 0] = spacing[0]
            affine[1, 1] = spacing[1]
            affine[2, 2] = spacing[2]
    
    img = nib.Nifti1Image(data, affine)
    nib.save(img, output_path)


def get_slice(
    volume: np.ndarray,
    plane: str,
    slice_index: int,
    window_center: Optional[float] = None,
    window_width: Optional[float] = None
) -> np.ndarray:
    """
    获取指定平面的切片
    
    Args:
        volume: 3D 体数据 - NIfTI 格式通常是 [X, Y, Z] (sagittal, coronal, axial)
        plane: 'axial', 'coronal', 'sagittal'
        slice_index: 切片索引
        window_center: 窗位 (CT)
        window_width: 窗宽 (CT)
        
    Returns:
        2D 切片数组，正确调整方向以便显示
    """
    # NIfTI 标准格式通常是 [X, Y, Z] = [Sagittal, Coronal, Axial]
    # X: 左右方向 (sagittal)
    # Y: 前后方向 (coronal)  
    # Z: 上下方向 (axial)
    
    if plane == "axial":
        # 横断面 - 沿 Z 轴切片，显示 X-Y 平面
        slice_data = volume[:, :, slice_index]
        # 转置并翻转以获得正确的解剖方向 (左右正确，前后正确)
        slice_data = np.rot90(slice_data, k=1)
    elif plane == "coronal":
        # 冠状面 - 沿 Y 轴切片，显示 X-Z 平面
        slice_data = volume[:, slice_index, :]
        # 转置并翻转以获得正确的解剖方向
        slice_data = np.rot90(slice_data, k=1)
    elif plane == "sagittal":
        # 矢状面 - 沿 X 轴切片，显示 Y-Z 平面
        slice_data = volume[slice_index, :, :]
        # 转置并翻转以获得正确的解剖方向
        slice_data = np.rot90(slice_data, k=1)
    else:
        raise ValueError(f"Unknown plane: {plane}")
    
    # 应用窗宽窗位
    if window_center is not None and window_width is not None:
        slice_data = apply_window(slice_data, window_center, window_width)
    
    return slice_data


def apply_window(
    data: np.ndarray,
    window_center: float,
    window_width: float
) -> np.ndarray:
    """
    应用 CT 窗宽窗位
    """
    min_val = window_center - window_width / 2
    max_val = window_center + window_width / 2
    
    data = np.clip(data, min_val, max_val)
    data = ((data - min_val) / (max_val - min_val) * 255).astype(np.uint8)
    
    return data


def normalize_to_uint8(data: np.ndarray) -> np.ndarray:
    """
    归一化到 0-255
    """
    min_val = np.min(data)
    max_val = np.max(data)
    
    if max_val - min_val > 0:
        data = ((data - min_val) / (max_val - min_val) * 255).astype(np.uint8)
    else:
        data = np.zeros_like(data, dtype=np.uint8)
    
    return data


def slice_to_base64(
    slice_data: np.ndarray,
    colormap: Optional[str] = None
) -> str:
    """
    将切片转换为 Base64 编码的 PNG 图像
    """
    # 归一化
    if slice_data.dtype != np.uint8:
        slice_data = normalize_to_uint8(slice_data)
    
    # 创建图像
    if colormap and len(slice_data.shape) == 2:
        # 应用伪彩色
        from matplotlib import cm
        cmap = cm.get_cmap(colormap)
        colored = cmap(slice_data / 255.0)
        slice_data = (colored[:, :, :3] * 255).astype(np.uint8)
    
    img = Image.fromarray(slice_data)
    
    # 转换为 Base64
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    
    return base64.b64encode(buffer.read()).decode()


def mask_to_base64(
    mask_data: np.ndarray,
    alpha: float = 0.5
) -> str:
    """
    将分割蒙版转换为 Base64 编码的 RGBA PNG
    """
    # 创建彩色标签图
    unique_labels = np.unique(mask_data)
    unique_labels = unique_labels[unique_labels > 0]  # 排除背景
    
    # 生成颜色映射
    colors = generate_label_colors(len(unique_labels) + 1)
    
    # 创建 RGBA 图像
    h, w = mask_data.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    
    for i, label in enumerate(unique_labels):
        mask = mask_data == label
        color = colors[int(label) % len(colors)]
        rgba[mask, 0] = color[0]
        rgba[mask, 1] = color[1]
        rgba[mask, 2] = color[2]
        rgba[mask, 3] = int(alpha * 255)
    
    img = Image.fromarray(rgba, mode='RGBA')
    
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    
    return base64.b64encode(buffer.read()).decode()


def generate_label_colors(n: int) -> list:
    """
    生成 n 个区分度高的颜色
    """
    colors = [
        (255, 0, 0),      # 红
        (0, 255, 0),      # 绿
        (0, 0, 255),      # 蓝
        (255, 255, 0),    # 黄
        (255, 0, 255),    # 品红
        (0, 255, 255),    # 青
        (255, 128, 0),    # 橙
        (128, 0, 255),    # 紫
        (0, 255, 128),    # 春绿
        (255, 0, 128),    # 玫红
        (128, 255, 0),    # 黄绿
        (0, 128, 255),    # 天蓝
    ]
    
    # 如果需要更多颜色，循环使用
    while len(colors) < n:
        colors.extend(colors)
    
    return colors[:n]


# 常用 CT 窗宽窗位预设
CT_WINDOWS = {
    "lung": {"center": -600, "width": 1500},       # 肺窗
    "mediastinum": {"center": 40, "width": 400},   # 纵隔窗
    "bone": {"center": 400, "width": 1800},        # 骨窗
    "brain": {"center": 40, "width": 80},          # 脑窗
    "liver": {"center": 60, "width": 150},         # 肝窗
    "abdomen": {"center": 40, "width": 350},       # 腹部窗
}

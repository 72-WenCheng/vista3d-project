"""
文件上传路由
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse
from typing import List
import os
import httpx
import tempfile
import io
import numpy as np
import nibabel as nib
import pydicom
import nrrd

from app.models.schemas import UploadResponse
from app.services.storage import volume_store
from app.core.config import settings

router = APIRouter()

# 支持的文件格式
ALLOWED_EXTENSIONS = {'.nii', '.nii.gz', '.nrrd', '.dcm'}


def _safe_float(value, default: float = 1.0) -> float:
    """Best-effort parse to float with fallback."""
    if value is None:
        return default
    try:
        return float(value)
    except Exception:
        try:
            if hasattr(value, "__len__") and len(value) > 0:
                return float(value[0])
        except Exception:
            pass
    return default


def _safe_int(value, default: int = 0) -> int:
    """Best-effort parse to int with fallback."""
    if value is None:
        return default
    try:
        return int(value)
    except Exception:
        try:
            return int(float(value))
        except Exception:
            return default


def _spacing_from_ref_ds(ref) -> tuple[float, float, float]:
    """Read spacing robustly from DICOM metadata."""
    pixel_spacing = getattr(ref, "PixelSpacing", None)
    spacing_y = 1.0
    spacing_x = 1.0
    if pixel_spacing is not None:
        try:
            if len(pixel_spacing) > 0:
                spacing_y = _safe_float(pixel_spacing[0], 1.0)
            if len(pixel_spacing) > 1:
                spacing_x = _safe_float(pixel_spacing[1], 1.0)
        except Exception:
            spacing_y, spacing_x = 1.0, 1.0

    spacing_z = _safe_float(getattr(ref, "SliceThickness", None), 0.0)
    if spacing_z <= 0:
        spacing_z = _safe_float(getattr(ref, "SpacingBetweenSlices", None), 1.0)
    if spacing_z <= 0:
        spacing_z = 1.0
    return spacing_x, spacing_y, spacing_z

# NVIDIA 官方示例数据集
EXAMPLE_DATASETS = {
    'abdomen': {
        'name': 'Abdomen CT',
        'name_cn': '腹部 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-1.nii.gz',
    },
    'chest': {
        'name': 'Chest CT',
        'name_cn': '胸部 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-2.nii.gz',
    },
    'upper_body': {
        'name': 'Upper Body CT',
        'name_cn': '上身 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-3.nii.gz',
    },
    'bone_lesion': {
        'name': 'Bone Lesion CT',
        'name_cn': '骨病变 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-4.nii.gz',
    },
    'colon_tumor': {
        'name': 'Colon Tumor CT',
        'name_cn': '结肠肿瘤 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-5.nii.gz',
    },
    'hepatic_tumor': {
        'name': 'Hepatic Tumor CT',
        'name_cn': '肝肿瘤 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-6.nii.gz',
    },
    'pancreas_tumor': {
        'name': 'Pancreas Tumor CT',
        'name_cn': '胰腺肿瘤 CT',
        'url': 'https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-7.nii.gz',
    },
}


def validate_file(filename: str, size: int) -> None:
    """验证上传文件"""
    # 检查扩展名
    ext = ''.join(os.path.splitext(filename)[1:]).lower()
    if not any(filename.lower().endswith(e) for e in ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式。支持: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # 检查大小
    if size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"文件过大。最大支持 {settings.MAX_UPLOAD_SIZE // 1024 // 1024}MB"
        )


def _build_nifti_from_dicom_series(items: List[tuple[str, bytes]]) -> tuple[bytes, str]:
    """
    将 DICOM 序列转换为 NIfTI(.nii.gz)字节流，便于复用现有处理链路。
    items: [(filename, content), ...]
    """
    if not items:
        raise HTTPException(status_code=400, detail="未上传任何 DICOM 文件")

    datasets = []
    for filename, content in items:
        try:
            ds = pydicom.dcmread(io.BytesIO(content), force=True)
            arr = ds.pixel_array.astype(np.float32)
            slope = _safe_float(getattr(ds, "RescaleSlope", None), 1.0)
            intercept = _safe_float(getattr(ds, "RescaleIntercept", None), 0.0)
            arr = arr * slope + intercept
            z_pos = None
            image_pos = getattr(ds, "ImagePositionPatient", None)
            try:
                if image_pos is not None and len(image_pos) >= 3:
                    z_pos = _safe_float(image_pos[2], None)
            except Exception:
                z_pos = None
            inst = _safe_int(getattr(ds, "InstanceNumber", None), 0)
            datasets.append((z_pos, inst, arr, ds))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"DICOM 解析失败: {filename} ({e})")

    # 优先按 z 坐标排序，其次按 InstanceNumber
    if any(x[0] is not None for x in datasets):
        datasets.sort(key=lambda x: (x[0] is None, x[0] if x[0] is not None else x[1]))
    else:
        datasets.sort(key=lambda x: x[1])

    slices = [x[2] for x in datasets]
    try:
        volume = np.stack(slices, axis=-1)  # [H, W, Z]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"DICOM 序列堆叠失败: {e}")

    ref = datasets[0][3]
    spacing_x, spacing_y, spacing_z = _spacing_from_ref_ds(ref)

    affine = np.diag([spacing_x, spacing_y, spacing_z, 1.0])
    img = nib.Nifti1Image(volume, affine=affine)

    with tempfile.NamedTemporaryFile(suffix=".nii.gz", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        nib.save(img, tmp_path)
        with open(tmp_path, "rb") as f:
            nii_bytes = f.read()
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    patient = str(getattr(ref, "PatientID", "dicom_series")).strip() or "dicom_series"
    filename = f"{patient}.nii.gz"
    return nii_bytes, filename


def _build_nifti_from_nrrd(content: bytes, filename: str) -> tuple[bytes, str]:
    """
    将 NRRD 转换为 NIfTI(.nii.gz)字节流，统一后续显示/分割链路，避免坐标解释不一致。
    """
    with tempfile.NamedTemporaryFile(suffix=".nrrd", delete=False) as tmp:
        tmp_path = tmp.name
        tmp.write(content)
    try:
        data, header = nrrd.read(tmp_path)
    except Exception as e:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise HTTPException(status_code=400, detail=f"NRRD 解析失败: {e}")
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    spacing = header.get("spacings", [1.0, 1.0, 1.0])
    sx = float(spacing[0]) if len(spacing) > 0 else 1.0
    sy = float(spacing[1]) if len(spacing) > 1 else 1.0
    sz = float(spacing[2]) if len(spacing) > 2 else 1.0
    affine = np.diag([sx, sy, sz, 1.0])
    img = nib.Nifti1Image(np.asarray(data, dtype=np.float32), affine=affine)

    with tempfile.NamedTemporaryFile(suffix=".nii.gz", delete=False) as out:
        out_path = out.name
    try:
        nib.save(img, out_path)
        with open(out_path, "rb") as f:
            nii_bytes = f.read()
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass

    base = os.path.splitext(filename)[0] or "converted"
    return nii_bytes, f"{base}.nii.gz"


@router.post("/upload", response_model=UploadResponse)
async def upload_volume(file: UploadFile = File(...)):
    """
    上传 3D 医学影像文件
    
    支持格式:
    - NIfTI (.nii, .nii.gz)
    - NRRD (.nrrd)
    - DICOM (.dcm) - 单文件
    
    返回 volume_id 用于后续操作
    """
    # 读取文件内容
    content = await file.read()
    
    # 验证
    validate_file(file.filename, len(content))
    
    try:
        # 单文件 DICOM：按单切片序列转换为 NIfTI 处理
        if file.filename.lower().endswith(".dcm"):
            content_nii, filename_nii = _build_nifti_from_dicom_series([(file.filename, content)])
            print(f"[upload] DICOM -> NIfTI: {file.filename} -> {filename_nii}")
            metadata = volume_store.save_uploaded_file(content_nii, filename_nii)
        elif file.filename.lower().endswith(".nrrd"):
            # NRRD 统一转 NIfTI，避免显示链路与推理链路坐标解释不一致
            content_nii, filename_nii = _build_nifti_from_nrrd(content, file.filename)
            print(f"[upload] NRRD -> NIfTI: {file.filename} -> {filename_nii}")
            metadata = volume_store.save_uploaded_file(content_nii, filename_nii)
        else:
            # 保存文件
            print(f"[upload] 保持原格式: {file.filename}")
            metadata = volume_store.save_uploaded_file(content, file.filename)

        return UploadResponse(
            volume_id=metadata["volume_id"],
            filename=metadata["filename"],
            size_bytes=metadata["size_bytes"],
            dimensions=metadata.get("dimensions", [0, 0, 0]),
            spacing=metadata.get("spacing", [1.0, 1.0, 1.0])
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件处理失败: {str(e)}")


@router.post("/upload-dicom-series", response_model=UploadResponse)
async def upload_dicom_series(request: Request):
    """
    上传 DICOM 序列（多文件或整个文件夹）。
    会在后端合成为一个 NIfTI 体数据对象。
    """
    # 放宽 multipart 文件数量限制，避免大序列(>1000)被框架默认值拦截
    try:
        form = await request.form(max_files=5000, max_fields=8000)
    except TypeError:
        # 兼容少数旧版本 Starlette（不支持 max_files/max_fields 参数）
        form = await request.form()

    files = form.getlist("files")
    if not files:
        # 兼容其他字段名
        files = form.getlist("file")
    if not files:
        raise HTTPException(status_code=400, detail="未接收到 DICOM 文件")

    items: List[tuple[str, bytes]] = []
    total_size = 0
    for f in files:
        # 兼容 FastAPI/Starlette UploadFile 的不同实现，避免严格 isinstance 误判
        filename = getattr(f, "filename", None)
        file_read = getattr(f, "read", None)
        if not filename or not callable(file_read):
            raise HTTPException(status_code=400, detail="上传字段格式错误，请重新选择 DICOM 文件")
        # 医院常见无扩展名 DICOM（如 IM0001 / 000123），这里也放行
        if "." in filename and not filename.lower().endswith(".dcm"):
            raise HTTPException(status_code=400, detail=f"多文件上传仅支持 DICOM，收到: {filename}")
        content = await f.read()
        total_size += len(content)
        if total_size > settings.MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"DICOM 序列总大小过大。最大支持 {settings.MAX_UPLOAD_SIZE // 1024 // 1024}MB"
            )
        items.append((f.filename, content))

    try:
        content_nii, filename_nii = _build_nifti_from_dicom_series(items)
        # 保存文件
        metadata = volume_store.save_uploaded_file(content_nii, filename_nii)
        
        return UploadResponse(
            volume_id=metadata["volume_id"],
            filename=metadata["filename"],
            size_bytes=metadata["size_bytes"],
            dimensions=metadata.get("dimensions", [0, 0, 0]),
            spacing=metadata.get("spacing", [1.0, 1.0, 1.0])
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DICOM 序列处理失败: {str(e)}")


@router.get("/volumes")
async def list_volumes():
    """列出所有已上传的体数据"""
    volumes = volume_store.list_volumes()
    return {
        "total": len(volumes),
        "volumes": volumes
    }


@router.get("/volumes/{volume_id}")
async def get_volume_info(volume_id: str):
    """获取体数据详细信息"""
    metadata = volume_store.get_volume_metadata(volume_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    return metadata


@router.delete("/volumes/{volume_id}")
async def delete_volume(volume_id: str):
    """删除体数据及其分割结果"""
    success = volume_store.delete_volume(volume_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    return {"message": "删除成功", "volume_id": volume_id}


@router.get("/examples")
async def list_examples():
    """列出所有可用的示例数据集"""
    return {
        "examples": [
            {"id": k, **v} for k, v in EXAMPLE_DATASETS.items()
        ]
    }


@router.post("/load-example/{example_id}", response_model=UploadResponse)
async def load_example(example_id: str):
    """
    加载 NVIDIA 官方示例数据集
    
    从 NVIDIA 服务器下载示例 CT 数据并保存到本地
    """
    if example_id not in EXAMPLE_DATASETS:
        raise HTTPException(
            status_code=404,
            detail=f"示例数据集不存在: {example_id}"
        )
    
    dataset = EXAMPLE_DATASETS[example_id]
    url = dataset['url']
    filename = f"{dataset['name_cn']}.nii.gz"
    
    print(f"[加载示例] 下载 {dataset['name_cn']} 从 {url}")
    
    try:
        # 下载文件
        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            response = await client.get(url)
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=500,
                    detail=f"下载失败: HTTP {response.status_code}"
                )
            
            content = response.content
            print(f"[加载示例] 下载完成，大小: {len(content) / 1024 / 1024:.1f} MB")
        
        # 保存到 volume store
        metadata = volume_store.save_uploaded_file(content, filename)
        
        # 保存示例 URL 用于分割（更新缓存中的元数据）
        metadata['example_url'] = url
        metadata['example_id'] = example_id
        volume_store._metadata_cache[metadata['volume_id']]['example_url'] = url
        
        # 同时更新磁盘上的元数据文件
        volume_store.update_volume_metadata(metadata['volume_id'], {'example_url': url})
        
        return UploadResponse(
            volume_id=metadata["volume_id"],
            filename=metadata["filename"],
            size_bytes=metadata["size_bytes"],
            dimensions=metadata.get("dimensions", [0, 0, 0]),
            spacing=metadata.get("spacing", [1.0, 1.0, 1.0])
        )
    
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="下载超时，请重试")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"加载失败: {str(e)}")

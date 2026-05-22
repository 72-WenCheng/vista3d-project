"""
结果导出路由
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from typing import Optional, List
import os
import tempfile
import zipfile
from io import BytesIO
import traceback

from starlette.background import BackgroundTask

from app.models.schemas import ExportFormat, ExportRequest, ExportResponse
from app.services.storage import volume_store
from app.utils.volume_utils import save_nifti

router = APIRouter()


@router.post("/export", response_model=ExportResponse)
async def export_segmentation(request: ExportRequest):
    """
    导出分割结果
    
    支持格式:
    - nifti: NIfTI 格式 (.nii.gz) - 标准医学影像格式
    - nrrd: NRRD 格式 (.nrrd) - 原始分割结果格式
    - stl: STL 格式 (.stl) - 3D 打印/可视化网格
    
    可指定 class_labels 只导出特定器官
    """
    # 获取分割结果
    mask_metadata = volume_store.get_mask_metadata(request.mask_id)
    if not mask_metadata:
        raise HTTPException(status_code=404, detail="分割结果不存在")
    
    mask_file = mask_metadata.get("mask_file")
    if not mask_file or not os.path.exists(mask_file):
        raise HTTPException(status_code=500, detail="分割结果文件不存在")
    
    try:
        if request.format == ExportFormat.NRRD:
            # 直接返回 NRRD 文件
            filename = f"segmentation_{request.mask_id}.nrrd"
            return ExportResponse(
                download_url=f"/api/v1/export/{request.mask_id}/download?format=nrrd",
                filename=filename,
                format=request.format,
                size_bytes=os.path.getsize(mask_file)
            )
        
        elif request.format == ExportFormat.NIFTI:
            # 转换为 NIfTI
            mask_data = volume_store.get_mask_data(request.mask_id)
            
            # 如果指定了类别，只保留这些类别
            if request.class_labels:
                import numpy as np
                filtered_mask = np.zeros_like(mask_data)
                for label in request.class_labels:
                    filtered_mask[mask_data == label] = label
                mask_data = filtered_mask
            
            # 创建临时文件
            temp_dir = tempfile.mkdtemp()
            nifti_path = os.path.join(temp_dir, f"segmentation_{request.mask_id}.nii.gz")
            save_nifti(mask_data, nifti_path)
            
            filename = f"segmentation_{request.mask_id}.nii.gz"
            return ExportResponse(
                download_url=f"/api/v1/export/{request.mask_id}/download?format=nifti",
                filename=filename,
                format=request.format,
                size_bytes=os.path.getsize(nifti_path)
            )
        
        elif request.format == ExportFormat.STL:
            # 转换为 STL 网格
            filename = f"segmentation_{request.mask_id}.stl"
            return ExportResponse(
                download_url=f"/api/v1/export/{request.mask_id}/download?format=stl&labels={','.join(map(str, request.class_labels or []))}",
                filename=filename,
                format=request.format,
                size_bytes=0  # 大小在下载时计算
            )
        
        else:
            raise HTTPException(status_code=400, detail=f"不支持的格式: {request.format}")
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@router.get("/export/{mask_id}/download")
async def download_segmentation(
    mask_id: str,
    format: str = "nrrd",
    labels: Optional[str] = None
):
    """
    下载分割结果文件
    """
    mask_metadata = volume_store.get_mask_metadata(mask_id)
    if not mask_metadata:
        raise HTTPException(status_code=404, detail="分割结果不存在")
    
    mask_file = mask_metadata.get("mask_file")
    
    # 解析标签
    class_labels = None
    if labels:
        try:
            class_labels = [int(l) for l in labels.split(",") if l]
        except:
            pass
    
    if format == "nrrd":
        if not os.path.exists(mask_file):
            raise HTTPException(status_code=404, detail="文件不存在")
        
        return FileResponse(
            mask_file,
            media_type="application/octet-stream",
            filename=f"segmentation_{mask_id}.nrrd"
        )
    
    elif format == "nifti":
        import numpy as np
        mask_data = volume_store.get_mask_data(mask_id)
        
        if class_labels:
            filtered_mask = np.zeros_like(mask_data)
            for label in class_labels:
                filtered_mask[mask_data == label] = label
            mask_data = filtered_mask
        
        # 创建临时 NIfTI 文件
        temp_dir = tempfile.mkdtemp()
        nifti_path = os.path.join(temp_dir, f"segmentation_{mask_id}.nii.gz")
        save_nifti(mask_data, nifti_path)
        
        return FileResponse(
            nifti_path,
            media_type="application/gzip",
            filename=f"segmentation_{mask_id}.nii.gz"
        )
    
    elif format == "stl":
        # 转换为 STL
        try:
            import numpy as np
            from skimage import measure
            from stl import mesh as stl_mesh
            
            mask_data = volume_store.get_mask_data(mask_id)
            
            # 如果指定了标签，只处理这些标签
            if class_labels:
                combined_mask = np.zeros_like(mask_data, dtype=bool)
                for label in class_labels:
                    combined_mask |= (mask_data == label)
                mask_data = combined_mask.astype(np.uint8)
            else:
                mask_data = (mask_data > 0).astype(np.uint8)
            
            # 使用 marching cubes 生成网格
            verts, faces, normals, values = measure.marching_cubes(
                mask_data, 
                level=0.5,
                spacing=(1.0, 1.0, 1.0)
            )
            
            # 创建 STL 网格
            stl_data = stl_mesh.Mesh(np.zeros(faces.shape[0], dtype=stl_mesh.Mesh.dtype))
            for i, f in enumerate(faces):
                for j in range(3):
                    stl_data.vectors[i][j] = verts[f[j], :]

            # numpy-stl 的 save() 需要 filename（用于 STL header），
            # 因此先写入临时文件，再用 FileResponse 下载并在发送后清理。
            fd, tmp_path = tempfile.mkstemp(prefix=f"seg_{mask_id}_", suffix=".stl")
            os.close(fd)
            stl_data.save(tmp_path)  # binary STL

            return FileResponse(
                tmp_path,
                media_type="application/octet-stream",
                filename=f"segmentation_{mask_id}.stl",
                background=BackgroundTask(lambda p=tmp_path: os.path.exists(p) and os.unlink(p)),
            )
        
        except ImportError:
            raise HTTPException(
                status_code=500, 
                detail="STL 导出需要安装 numpy-stl 和 scikit-image"
            )
        except Exception as e:
            print("[export/stl] 异常详情：")
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=f"STL 转换失败: {str(e)}")
    
    else:
        raise HTTPException(status_code=400, detail=f"不支持的格式: {format}")


@router.get("/export/{mask_id}/preview")
async def preview_3d(mask_id: str):
    """
    获取 3D 预览数据（用于前端 WebGL 渲染）
    
    返回简化的网格数据用于快速预览
    """
    try:
        import numpy as np
        from skimage import measure
        
        mask_data = volume_store.get_mask_data(mask_id)
        if mask_data is None:
            raise HTTPException(status_code=404, detail="分割结果不存在")
        
        # 下采样以提高性能
        from scipy import ndimage
        zoom_factor = 0.25  # 缩小到 1/4
        downsampled = ndimage.zoom(mask_data, zoom_factor, order=0)
        
        # 获取各个类别的网格
        meshes = {}
        unique_labels = np.unique(downsampled)
        
        from app.services.vista3d_client import ORGAN_LABELS
        
        for label in unique_labels:
            if label == 0:
                continue
            
            binary_mask = (downsampled == label).astype(np.uint8)
            
            try:
                verts, faces, _, _ = measure.marching_cubes(
                    binary_mask,
                    level=0.5
                )
                
                label_int = int(label)
                label_info = ORGAN_LABELS.get(label_int, {"name": f"class_{label_int}"})
                
                meshes[label_int] = {
                    "name": label_info.get("name", f"class_{label_int}"),
                    "name_cn": label_info.get("name_cn", ""),
                    "vertices": verts.tolist(),
                    "faces": faces.tolist(),
                    "vertex_count": len(verts),
                    "face_count": len(faces)
                }
            except:
                continue
        
        return {
            "mask_id": mask_id,
            "meshes": meshes,
            "total_classes": len(meshes)
        }
    
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="3D 预览需要安装 scikit-image 和 scipy"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"预览生成失败: {str(e)}")

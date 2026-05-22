"""
体数据切片路由
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional

from app.models.schemas import ViewPlane, SliceRequest, SliceResponse
from app.services.storage import volume_store
from app.utils.volume_utils import (
    get_slice, 
    slice_to_base64, 
    mask_to_base64,
    CT_WINDOWS
)

router = APIRouter()


@router.get("/volume/{volume_id}/slice")
async def get_volume_slice(
    volume_id: str,
    plane: ViewPlane = Query(..., description="视图平面: axial/coronal/sagittal"),
    index: int = Query(..., description="切片索引"),
    mask_id: Optional[str] = Query(None, description="叠加分割结果ID"),
    window_preset: Optional[str] = Query(None, description="窗宽窗位预设: lung/bone/liver/abdomen"),
    window_center: Optional[float] = Query(None, description="自定义窗位"),
    window_width: Optional[float] = Query(None, description="自定义窗宽"),
    visible_labels: Optional[str] = Query(None, description="要显示的器官标签列表，逗号分隔")
):
    """
    获取体数据切片
    
    返回指定平面和索引的 2D 切片图像 (Base64 PNG)
    
    视图平面:
    - axial: 横断面 (从头到脚)
    - coronal: 冠状面 (从前到后)
    - sagittal: 矢状面 (从左到右)
    
    窗宽窗位预设:
    - lung: 肺窗 (C:-600, W:1500)
    - bone: 骨窗 (C:400, W:1800)
    - liver: 肝窗 (C:60, W:150)
    - abdomen: 腹部窗 (C:40, W:350)
    """
    # 加载体数据
    volume_data = volume_store.get_volume_data(volume_id)
    if volume_data is None:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    # 确定切片范围
    # NIfTI 格式: [X, Y, Z] = [Sagittal, Coronal, Axial]
    if plane == ViewPlane.AXIAL:
        total_slices = volume_data.shape[2]  # Z 轴
    elif plane == ViewPlane.CORONAL:
        total_slices = volume_data.shape[1]  # Y 轴
    else:  # sagittal
        total_slices = volume_data.shape[0]  # X 轴
    
    if index < 0 or index >= total_slices:
        raise HTTPException(
            status_code=400, 
            detail=f"切片索引超出范围。有效范围: 0-{total_slices-1}"
        )
    
    # 处理窗宽窗位
    wc, ww = window_center, window_width
    if window_preset and window_preset in CT_WINDOWS:
        preset = CT_WINDOWS[window_preset]
        wc = preset["center"]
        ww = preset["width"]
    
    # 获取切片
    try:
        slice_data = get_slice(
            volume_data, 
            plane.value, 
            index,
            window_center=wc,
            window_width=ww
        )
        
        image_base64 = slice_to_base64(slice_data)
        
        # 如果有分割结果，叠加显示
        mask_base64 = None
        if mask_id:
            mask_data = volume_store.get_mask_data(mask_id)
            if mask_data is not None:
                import numpy as np
                
                mask_slice = get_slice(mask_data, plane.value, index)
                
                # 解析要显示的标签列表
                labels_to_show = None
                if visible_labels:
                    try:
                        labels_to_show = [int(x.strip()) for x in visible_labels.split(',') if x.strip()]
                    except:
                        labels_to_show = None
                
                # 如果指定了显示标签，只显示这些标签
                if labels_to_show:
                    filtered_mask = np.zeros_like(mask_slice)
                    for label in labels_to_show:
                        filtered_mask[mask_slice == label] = label
                    mask_slice = filtered_mask
                
                mask_base64 = mask_to_base64(mask_slice, alpha=0.5)
        
        return SliceResponse(
            image_base64=image_base64,
            mask_base64=mask_base64,
            slice_index=index,
            total_slices=total_slices,
            plane=plane
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"切片生成失败: {str(e)}")


@router.get("/volume/{volume_id}/dimensions")
async def get_volume_dimensions(volume_id: str):
    """获取体数据各平面的切片数量"""
    volume_data = volume_store.get_volume_data(volume_id)
    if volume_data is None:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    # NIfTI 格式: [X, Y, Z] = [Sagittal, Coronal, Axial]
    return {
        "volume_id": volume_id,
        "shape": list(volume_data.shape),
        "slices": {
            "axial": volume_data.shape[2],     # Z 轴
            "coronal": volume_data.shape[1],   # Y 轴
            "sagittal": volume_data.shape[0]   # X 轴
        }
    }


@router.get("/volume/{volume_id}/range")
async def get_volume_range(volume_id: str):
    """获取体数据值范围（用于窗宽窗位调整）"""
    volume_data = volume_store.get_volume_data(volume_id)
    if volume_data is None:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    import numpy as np
    
    return {
        "volume_id": volume_id,
        "min": float(np.min(volume_data)),
        "max": float(np.max(volume_data)),
        "mean": float(np.mean(volume_data)),
        "std": float(np.std(volume_data))
    }


@router.get("/windows")
async def get_window_presets():
    """获取可用的窗宽窗位预设"""
    return {
        "presets": {
            name: {"center": preset["center"], "width": preset["width"]}
            for name, preset in CT_WINDOWS.items()
        }
    }

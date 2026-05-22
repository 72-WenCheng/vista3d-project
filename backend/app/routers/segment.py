"""
分割服务路由
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from typing import Optional, List
import time
import asyncio
import traceback
import httpx

from app.models.schemas import (
    AutoSegmentRequest, 
    InteractiveSegmentRequest,
    SegmentationResponse
)
from app.services.vista3d_client import vista3d_client, ORGAN_LABELS
from app.services.storage import volume_store

router = APIRouter()


@router.post("/segment/auto", response_model=SegmentationResponse)
async def auto_segment(request: AutoSegmentRequest, http_request: Request):
    """
    自动分割 - 分割所有或指定器官
    
    - 如果不指定 class_labels，将分割所有 117+ 种解剖结构
    - 指定 class_labels 可只分割特定器官，提高速度
    
    常用器官标签:
    - 1: 脾脏, 2: 右肾, 3: 左肾, 5: 肝脏
    - 51: 心脏, 52: 主动脉, 10-14: 肺叶
    """
    req_id = getattr(http_request.state, "request_id", "-")
    print(
        f"[segment/auto][{req_id}] start volume_id={request.volume_id} "
        f"class_labels={request.class_labels}"
    )
    # 验证体数据存在
    metadata = volume_store.get_volume_metadata(request.volume_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    file_path = metadata.get("file_path")
    if not file_path:
        raise HTTPException(status_code=500, detail="体数据文件路径无效")
    
    # 检查是否有示例 URL（从 NVIDIA 加载的示例数据集）
    example_url = metadata.get("example_url")
    
    try:
        start_time = time.time()
        
        if example_url:
            # 使用示例数据集的 HTTPS URL 直接调用 API
            print(f"[分割] 使用示例 URL: {example_url}")
            zip_content, api_metadata = await vista3d_client.segment_from_url(
                example_url,
                class_labels=request.class_labels
            )
        else:
            # 使用本地文件（将使用演示模式或需要配置 HTTPS 上传）
            zip_content, api_metadata = await vista3d_client.segment_from_file(
                file_path,
                class_labels=request.class_labels
            )
        
        processing_time = time.time() - start_time
        
        # 保存结果
        result_metadata = volume_store.save_segmentation_result(
            volume_id=request.volume_id,
            zip_content=zip_content,
            processing_time=processing_time,
            requested_labels=request.class_labels
        )
        
        print(
            f"[segment/auto][{req_id}] done mask_id={result_metadata['mask_id']} "
            f"classes_found={len(result_metadata.get('classes_found', []))} "
            f"elapsed={processing_time:.2f}s"
        )
        return SegmentationResponse(
            mask_id=result_metadata["mask_id"],
            volume_id=request.volume_id,
            classes_found=result_metadata.get("classes_found", []),
            classes_missing=result_metadata.get("classes_missing", []),
            processing_time=processing_time
        )
    
    except httpx.TimeoutException:
        print(f"[segment/auto][{req_id}] timeout")
        raise HTTPException(
            status_code=504,
            detail="分割超时：推理耗时过长，请稍后重试，或减少分割目标/使用更小数据集"
        )
    except asyncio.TimeoutError:
        print(f"[segment/auto][{req_id}] timeout")
        raise HTTPException(
            status_code=504,
            detail="分割超时：推理耗时过长，请稍后重试，或减少分割目标/使用更小数据集"
        )
    except Exception as e:
        print(f"[segment/auto][{req_id}] 异常详情：")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"分割失败: {str(e)}")


@router.post("/segment/interactive", response_model=SegmentationResponse)
async def interactive_segment(request: InteractiveSegmentRequest, http_request: Request):
    """
    交互式分割 - 基于用户点击
    
    注意：NVIDIA VISTA3D 云端 API 的 points 参数不会限制输出。
    当前实现会先执行一次全器官分割，然后根据点击位置找到对应的器官。
    
    用户通过点击图像来引导分割:
    - points: 点击坐标列表 [[x, y, z], ...]
    - point_labels: 每个点的标签 (1=前景/要分割的区域, 0=背景)
    """
    req_id = getattr(http_request.state, "request_id", "-")
    print(
        f"[segment/interactive][{req_id}] start volume_id={request.volume_id} "
        f"points={len(request.points)} existing_mask_id={request.existing_mask_id}"
    )
    # 验证体数据存在
    metadata = volume_store.get_volume_metadata(request.volume_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="体数据不存在")
    
    if len(request.points) != len(request.point_labels):
        raise HTTPException(
            status_code=400, 
            detail="points 和 point_labels 数量必须一致"
        )
    
    # 检查是否有示例 URL（从 NVIDIA 加载的示例数据集）
    example_url = metadata.get("example_url")
    if not example_url:
        raise HTTPException(
            status_code=400, 
            detail="交互式分割目前仅支持使用 NVIDIA 示例数据集。请先加载示例数据。"
        )
    
    try:
        start_time = time.time()
        
        # 将点击坐标转换为整数
        int_points = [[int(round(p[0])), int(round(p[1])), int(round(p[2]))] for p in request.points]
        
        print(f"[交互分割] 收到请求:")
        print(f"  - volume_id: {request.volume_id}")
        print(f"  - points (整数): {int_points}")
        print(f"  - point_labels: {request.point_labels}")
        
        # 策略：先检查是否已有分割结果，如果有则直接查找点击位置的器官
        existing_mask = None
        if request.existing_mask_id:
            mask_meta = volume_store.get_mask_metadata(request.existing_mask_id)
            if mask_meta:
                existing_mask = mask_meta
        
        # 如果没有已有分割，先执行一次自动分割
        if not existing_mask:
            print("[交互分割] 无已有分割，先执行自动分割...")
            zip_content, _ = await vista3d_client.segment_from_url(example_url)
            temp_result = volume_store.save_segmentation_result(
                volume_id=request.volume_id,
                zip_content=zip_content,
                processing_time=0
            )
            existing_mask = volume_store.get_mask_metadata(temp_result["mask_id"])
        
        # 从分割结果中找到点击位置对应的器官标签
        from app.utils.volume_utils import load_nrrd
        mask_file = existing_mask.get("mask_file")
        if not mask_file:
            raise Exception("无法加载分割结果文件")
        
        mask_data, _ = load_nrrd(mask_file)
        
        # 获取点击位置的器官标签
        clicked_labels = set()
        for point, label in zip(int_points, request.point_labels):
            if label == 1:  # 前景点
                x, y, z = point
                # 边界检查
                if 0 <= x < mask_data.shape[0] and 0 <= y < mask_data.shape[1] and 0 <= z < mask_data.shape[2]:
                    organ_label = int(mask_data[x, y, z])
                    if organ_label > 0:
                        clicked_labels.add(organ_label)
                        print(f"  - 点 {point} 对应器官标签: {organ_label}")
        
        if not clicked_labels:
            raise HTTPException(
                status_code=400,
                detail="点击位置未检测到任何器官，请点击器官区域"
            )
        
        processing_time = time.time() - start_time
        
        # 返回已有分割结果，但只标记点击的器官为"找到"
        from app.services.vista3d_client import ORGAN_LABELS
        classes_found = []
        for label in clicked_labels:
            if label in ORGAN_LABELS:
                info = ORGAN_LABELS[label]
                classes_found.append({
                    "label": label,
                    "name": info["name"],
                    "name_cn": info["name_cn"]
                })
            else:
                classes_found.append({
                    "label": label,
                    "name": f"class_{label}"
                })
        
        print(
            f"[segment/interactive][{req_id}] done mask_id={existing_mask['mask_id']} "
            f"classes_found={len(classes_found)} elapsed={processing_time:.2f}s"
        )
        return SegmentationResponse(
            mask_id=existing_mask["mask_id"],
            volume_id=request.volume_id,
            classes_found=classes_found,
            processing_time=processing_time
        )
    
    except Exception as e:
        print(f"[segment/interactive][{req_id}] 异常详情：")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"交互式分割失败: {str(e)}")


@router.get("/segment/demo")
async def demo_segment():
    """
    演示分割 - 使用 NVIDIA 示例图像
    
    用于测试 API 连接是否正常
    """
    demo_url = "https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-1.nii.gz"
    
    try:
        start_time = time.time()
        
        zip_content, _ = await vista3d_client.segment_from_url(demo_url)
        
        processing_time = time.time() - start_time
        
        return {
            "status": "success",
            "message": "演示分割完成",
            "processing_time": processing_time,
            "result_size_bytes": len(zip_content)
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"演示分割失败: {str(e)}")


@router.get("/segment/{mask_id}")
async def get_segmentation_info(mask_id: str):
    """获取分割结果信息"""
    metadata = volume_store.get_mask_metadata(mask_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="分割结果不存在")
    
    return metadata


@router.get("/segment/{mask_id}/classes")
async def get_segmentation_classes(mask_id: str):
    """获取分割结果中检测到的类别"""
    metadata = volume_store.get_mask_metadata(mask_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="分割结果不存在")
    
    return {
        "mask_id": mask_id,
        "classes": metadata.get("classes_found", [])
    }

"""
VISTA3D API 客户端
支持云端 API 和本地部署两种模式

NVIDIA VISTA3D API 使用流程:
1. 先通过 Assets API 上传文件获取 presigned URL
2. 上传文件到 presigned URL
3. 使用返回的 asset URL 调用 VISTA3D 推理 API
"""

import httpx
import zipfile
import tempfile
import os
import numpy as np
import json
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
import asyncio
import uuid

from app.core.config import settings

# NVIDIA Assets API URL
ASSETS_API_URL = "https://api.nvcf.nvidia.com/v2/nvcf/assets"


# 支持的器官标签 (117+ 种)
ORGAN_LABELS = {
    1: {"name": "spleen", "name_cn": "脾脏", "category": "organ"},
    2: {"name": "kidney_right", "name_cn": "右肾", "category": "organ"},
    3: {"name": "kidney_left", "name_cn": "左肾", "category": "organ"},
    4: {"name": "gallbladder", "name_cn": "胆囊", "category": "organ"},
    5: {"name": "liver", "name_cn": "肝脏", "category": "organ"},
    6: {"name": "stomach", "name_cn": "胃", "category": "organ"},
    7: {"name": "pancreas", "name_cn": "胰腺", "category": "organ"},
    8: {"name": "adrenal_gland_right", "name_cn": "右肾上腺", "category": "organ"},
    9: {"name": "adrenal_gland_left", "name_cn": "左肾上腺", "category": "organ"},
    10: {"name": "lung_upper_lobe_left", "name_cn": "左肺上叶", "category": "lung"},
    11: {"name": "lung_lower_lobe_left", "name_cn": "左肺下叶", "category": "lung"},
    12: {"name": "lung_upper_lobe_right", "name_cn": "右肺上叶", "category": "lung"},
    13: {"name": "lung_middle_lobe_right", "name_cn": "右肺中叶", "category": "lung"},
    14: {"name": "lung_lower_lobe_right", "name_cn": "右肺下叶", "category": "lung"},
    15: {"name": "esophagus", "name_cn": "食管", "category": "organ"},
    16: {"name": "trachea", "name_cn": "气管", "category": "organ"},
    17: {"name": "thyroid_gland", "name_cn": "甲状腺", "category": "organ"},
    18: {"name": "small_bowel", "name_cn": "小肠", "category": "organ"},
    19: {"name": "duodenum", "name_cn": "十二指肠", "category": "organ"},
    20: {"name": "colon", "name_cn": "结肠", "category": "organ"},
    21: {"name": "urinary_bladder", "name_cn": "膀胱", "category": "organ"},
    22: {"name": "prostate", "name_cn": "前列腺", "category": "organ"},
    23: {"name": "kidney_cyst_left", "name_cn": "左肾囊肿", "category": "lesion"},
    24: {"name": "kidney_cyst_right", "name_cn": "右肾囊肿", "category": "lesion"},
    25: {"name": "sacrum", "name_cn": "骶骨", "category": "bone"},
    26: {"name": "vertebrae_S1", "name_cn": "S1椎骨", "category": "bone"},
    27: {"name": "vertebrae_L5", "name_cn": "L5椎骨", "category": "bone"},
    28: {"name": "vertebrae_L4", "name_cn": "L4椎骨", "category": "bone"},
    29: {"name": "vertebrae_L3", "name_cn": "L3椎骨", "category": "bone"},
    30: {"name": "vertebrae_L2", "name_cn": "L2椎骨", "category": "bone"},
    31: {"name": "vertebrae_L1", "name_cn": "L1椎骨", "category": "bone"},
    32: {"name": "vertebrae_T12", "name_cn": "T12椎骨", "category": "bone"},
    33: {"name": "vertebrae_T11", "name_cn": "T11椎骨", "category": "bone"},
    34: {"name": "vertebrae_T10", "name_cn": "T10椎骨", "category": "bone"},
    35: {"name": "vertebrae_T9", "name_cn": "T9椎骨", "category": "bone"},
    36: {"name": "vertebrae_T8", "name_cn": "T8椎骨", "category": "bone"},
    37: {"name": "vertebrae_T7", "name_cn": "T7椎骨", "category": "bone"},
    38: {"name": "vertebrae_T6", "name_cn": "T6椎骨", "category": "bone"},
    39: {"name": "vertebrae_T5", "name_cn": "T5椎骨", "category": "bone"},
    40: {"name": "vertebrae_T4", "name_cn": "T4椎骨", "category": "bone"},
    41: {"name": "vertebrae_T3", "name_cn": "T3椎骨", "category": "bone"},
    42: {"name": "vertebrae_T2", "name_cn": "T2椎骨", "category": "bone"},
    43: {"name": "vertebrae_T1", "name_cn": "T1椎骨", "category": "bone"},
    44: {"name": "vertebrae_C7", "name_cn": "C7椎骨", "category": "bone"},
    45: {"name": "vertebrae_C6", "name_cn": "C6椎骨", "category": "bone"},
    46: {"name": "vertebrae_C5", "name_cn": "C5椎骨", "category": "bone"},
    47: {"name": "vertebrae_C4", "name_cn": "C4椎骨", "category": "bone"},
    48: {"name": "vertebrae_C3", "name_cn": "C3椎骨", "category": "bone"},
    49: {"name": "vertebrae_C2", "name_cn": "C2椎骨", "category": "bone"},
    50: {"name": "vertebrae_C1", "name_cn": "C1椎骨", "category": "bone"},
    51: {"name": "heart", "name_cn": "心脏", "category": "organ"},
    52: {"name": "aorta", "name_cn": "主动脉", "category": "vessel"},
    53: {"name": "pulmonary_artery", "name_cn": "肺动脉", "category": "vessel"},
    54: {"name": "brachiocephalic_trunk", "name_cn": "头臂干", "category": "vessel"},
    55: {"name": "subclavian_artery_right", "name_cn": "右锁骨下动脉", "category": "vessel"},
    56: {"name": "subclavian_artery_left", "name_cn": "左锁骨下动脉", "category": "vessel"},
    57: {"name": "common_carotid_artery_right", "name_cn": "右颈总动脉", "category": "vessel"},
    58: {"name": "common_carotid_artery_left", "name_cn": "左颈总动脉", "category": "vessel"},
    59: {"name": "brachiocephalic_vein_left", "name_cn": "左头臂静脉", "category": "vessel"},
    60: {"name": "brachiocephalic_vein_right", "name_cn": "右头臂静脉", "category": "vessel"},
    61: {"name": "portal_vein_and_splenic_vein", "name_cn": "门静脉和脾静脉", "category": "vessel"},
    62: {"name": "inferior_vena_cava", "name_cn": "下腔静脉", "category": "vessel"},
    # ... 更多器官 (完整列表有 117+ 种)
}


class VISTA3DClient:
    """VISTA3D API 客户端"""
    
    def __init__(self):
        self.api_url = settings.VISTA3D_API_URL
        self.api_key = settings.NGC_API_KEY
        self.mode = settings.VISTA3D_MODE
        self.timeout = settings.REQUEST_TIMEOUT
    
    def _get_headers(self, asset_ids: Optional[List[str]] = None) -> Dict[str, str]:
        """获取请求头"""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/zip"
        }
        if self.mode == "cloud":
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        # 如果有 asset_id，添加到请求头
        if asset_ids:
            headers["NVCF-INPUT-ASSET-REFERENCES"] = ",".join(asset_ids)
        
        return headers

    def _is_zip_content(self, content: bytes) -> bool:
        """检查响应内容是否为 ZIP（PK 头）"""
        return len(content) >= 4 and content[:2] == b"PK"

    def _is_gzip_content(self, content: bytes) -> bool:
        """检查响应内容是否为 GZIP（常见 .nii.gz）"""
        return len(content) >= 2 and content[:2] == b"\x1f\x8b"

    def _is_local_multipart_infer(self) -> bool:
        """
        本机 Spark 上的 infer_api：multipart 上传到 .../infer
        配置示例: VISTA3D_MODE=local, VISTA3D_LOCAL_URL=http://127.0.0.1:9000/infer
        """
        if self.mode != "local":
            return False
        return self.api_url.rstrip("/").lower().endswith("/infer")

    async def _segment_via_local_upload(
        self,
        file_path: str,
        class_labels: Optional[List[int]] = None,
    ) -> Tuple[bytes, Dict[str, Any]]:
        """调用本机上传式推理服务，返回 nii.gz 或 zip 字节"""
        if class_labels:
            label_prompt = ",".join(str(x) for x in class_labels)
        else:
            label_prompt = "3"
        fname = os.path.basename(file_path)
        print(f"[VISTA3D] 本机上传推理: url={self.api_url}, file={fname}, label_prompt={label_prompt}")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            with open(file_path, "rb") as f:
                files = {"file": (fname, f, "application/octet-stream")}
                data = {"label_prompt": label_prompt}
                response = await client.post(self.api_url, files=files, data=data)
        if response.status_code != 200:
            raise Exception(
                f"本地推理服务错误: {response.status_code} - {self._safe_preview(response.content)}"
            )
        body = response.content
        if not (self._is_zip_content(body) or self._is_gzip_content(body)):
            raise Exception(
                "本地推理服务返回非分割二进制: "
                f"{self._safe_preview(body)}"
            )
        print(f"[VISTA3D] 本机推理成功，响应大小: {len(body)} bytes")
        return body, {"status": "success", "source": "local_upload"}

    def _safe_preview(self, content: bytes, limit: int = 500) -> str:
        """安全生成响应体预览，优先 JSON 其次 UTF-8 文本"""
        if not content:
            return "<empty>"
        clipped = content[:limit]
        try:
            parsed = json.loads(clipped.decode("utf-8", errors="replace"))
            return json.dumps(parsed, ensure_ascii=False)
        except Exception:
            return clipped.decode("utf-8", errors="replace")

    def _interesting_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """提取关键响应头，避免日志过长"""
        keep_prefixes = ("x-", "nvcf", "location", "content-type", "content-length")
        result: Dict[str, str] = {}
        for k, v in headers.items():
            lk = k.lower()
            if lk.startswith(keep_prefixes) or "asset" in lk or "result" in lk or "output" in lk:
                result[k] = v
        return result

    async def _try_fetch_result_from_json_or_headers(
        self,
        client: httpx.AsyncClient,
        json_data: Dict[str, Any],
        response_headers: Dict[str, str]
    ) -> Optional[bytes]:
        """尝试从 JSON 或响应头中提取结果 URL 并下载 ZIP"""
        candidate_urls: List[str] = []

        json_url_keys = [
            "url", "result_url", "download_url", "output_url",
            "zip_url", "result", "output"
        ]
        for key in json_url_keys:
            value = json_data.get(key)
            if isinstance(value, str) and value.startswith("http"):
                candidate_urls.append(value)

        header_url_keys = [
            "location", "Location",
            "x-nvcf-result-url", "X-NVCF-RESULT-URL",
            "x-result-url", "X-RESULT-URL",
            "x-output-url", "X-OUTPUT-URL",
        ]
        for key in header_url_keys:
            value = response_headers.get(key)
            if isinstance(value, str) and value.startswith("http"):
                candidate_urls.append(value)

        # 去重，保留顺序
        seen = set()
        candidate_urls = [u for u in candidate_urls if not (u in seen or seen.add(u))]

        for url in candidate_urls:
            try:
                print(f"[VISTA3D] 尝试下载异步结果: {url}")
                r = await client.get(url, timeout=self.timeout, follow_redirects=True)
                ctype = r.headers.get("content-type", "")
                if r.status_code == 200 and self._is_zip_content(r.content):
                    print(f"[VISTA3D] 异步结果下载成功，content-type={ctype}, size={len(r.content)}")
                    return r.content
                print(
                    f"[VISTA3D] 异步结果下载未得到 ZIP: status={r.status_code}, "
                    f"content-type={ctype}, body={self._safe_preview(r.content)}"
                )
            except Exception as ex:
                print(f"[VISTA3D] 异步结果下载失败: url={url}, error={ex}")

        return None
    
    async def _upload_to_temp_storage(self, file_path: str) -> str:
        """
        上传文件到临时存储获取 HTTPS URL
        使用 0x0.st 服务（支持较大文件）
        
        Args:
            file_path: 本地文件路径
            
        Returns:
            可访问的 HTTPS URL
        """
        file_name = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)
        
        print(f"[VISTA3D] 上传文件到临时存储: {file_name} ({file_size / 1024 / 1024:.1f} MB)")
        
        async with httpx.AsyncClient(timeout=600) as client:
            with open(file_path, "rb") as f:
                # 使用 0x0.st - 支持较大文件
                files = {"file": (file_name, f)}
                response = await client.post(
                    "https://0x0.st",
                    files=files
                )
            
            if response.status_code == 200:
                url = response.text.strip()
                print(f"[VISTA3D] 获取到临时 URL: {url}")
                return url
            else:
                # 尝试备用服务 transfer.sh
                print(f"[VISTA3D] 0x0.st 失败，尝试备用服务...")
                with open(file_path, "rb") as f:
                    response = await client.put(
                        f"https://transfer.sh/{file_name}",
                        content=f.read(),
                        headers={"Content-Type": "application/octet-stream"}
                    )
                
                if response.status_code == 200:
                    url = response.text.strip()
                    print(f"[VISTA3D] 获取到临时 URL: {url}")
                    return url
                else:
                    raise Exception(f"临时存储上传失败: {response.status_code} - {response.text}")
    
    async def _upload_to_assets_api(self, file_path: str) -> str:
        """
        上传文件到 NVIDIA Assets API 获取 HTTPS URL
        
        Args:
            file_path: 本地文件路径
            
        Returns:
            可访问的 HTTPS URL
        """
        file_name = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)
        
        # 确定 content type
        if file_path.endswith('.nii.gz'):
            content_type = "application/gzip"
        elif file_path.endswith('.nii'):
            content_type = "application/octet-stream"
        elif file_path.endswith('.nrrd'):
            content_type = "application/octet-stream"
        else:
            content_type = "application/octet-stream"
        
        # Step 1: 请求上传 URL
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        create_payload = {
            "contentType": content_type,
            "description": f"VISTA3D input: {file_name}"
        }
        
        async with httpx.AsyncClient(timeout=60) as client:
            # 创建 asset
            response = await client.post(
                ASSETS_API_URL,
                json=create_payload,
                headers=headers
            )
            
            if response.status_code not in [200, 201]:
                raise Exception(f"Failed to create asset: {response.status_code} - {response.text}")
            
            asset_info = response.json()
            upload_url = asset_info.get("uploadUrl")
            asset_id = asset_info.get("assetId")
            
            if not upload_url:
                raise Exception(f"No upload URL in response: {asset_info}")
            
            # Step 2: 上传文件到 presigned URL
            with open(file_path, "rb") as f:
                file_content = f.read()
            
            upload_headers = {
                "Content-Type": content_type,
                "x-amz-meta-nvcf-asset-description": f"VISTA3D input: {file_name}"
            }
            
            upload_response = await client.put(
                upload_url,
                content=file_content,
                headers=upload_headers,
                timeout=300  # 5分钟超时，文件可能很大
            )
            
            if upload_response.status_code not in [200, 201]:
                raise Exception(f"Failed to upload file: {upload_response.status_code} - {upload_response.text}")
            
            print(f"[VISTA3D] 文件上传成功, asset_id: {asset_id}")
            
            # 返回 asset_id（用于请求头）和 image URL 格式
            return asset_id
    
    async def segment_from_url(
        self, 
        image_url: str,
        class_labels: Optional[List[int]] = None
    ) -> Tuple[bytes, Dict[str, Any]]:
        """
        从 URL 分割图像
        
        Args:
            image_url: NIfTI 文件的 HTTPS URL
            class_labels: 指定器官标签列表
            
        Returns:
            (zip_content, metadata)
        """
        # 按官方示例使用 output 字段，返回可直接保存的分割文件（通常为 .nii.gz）
        data: Dict[str, Any] = {
            "image": image_url,
            "output": {
                "extension": ".nii.gz",
                "dtype": "uint8"
            }
        }

        # 新版请求格式：prompts.classes
        if class_labels:
            data["prompts"] = {"classes": class_labels}
        
        if self.mode == "local" and self._is_local_multipart_infer():
            import tempfile
            print(f"[VISTA3D] 本机上传模式: 下载影像 {image_url[:80]}...")
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                r = await client.get(image_url)
                if r.status_code != 200:
                    raise Exception(f"下载影像失败: {r.status_code} - {self._safe_preview(r.content)}")
                lower = image_url.lower()
                suf = ".nii.gz" if lower.endswith(".nii.gz") else ".nii"
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suf)
                try:
                    tmp.write(r.content)
                    tmp.close()
                    return await self._segment_via_local_upload(tmp.name, class_labels)
                finally:
                    try:
                        os.unlink(tmp.name)
                    except OSError:
                        pass

        print(f"[VISTA3D] 发送分割请求: image={image_url[:60]}..., labels={class_labels}")
        
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            response = await client.post(
                self.api_url,
                json=data,
                headers=self._get_headers()
            )

            content_type = response.headers.get("content-type", "")
            response_size = len(response.content)
            print(
                f"[VISTA3D] 响应状态={response.status_code}, "
                f"content-type={content_type}, size={response_size} bytes"
            )

            if response.status_code != 200:
                preview = self._safe_preview(response.content)
                hdrs = self._interesting_headers(dict(response.headers))
                raise Exception(
                    f"VISTA3D API error: status={response.status_code}, "
                    f"content_type={content_type}, headers={hdrs}, body_preview={preview}"
                )

            # 支持两类二进制结果：
            # 1) ZIP（旧流程）
            # 2) NIfTI GZIP（官方示例 output=.nii.gz）
            if self._is_zip_content(response.content) or self._is_gzip_content(response.content):
                print(f"[VISTA3D] 分割成功，二进制大小: {response_size} bytes")
                return response.content, {"status": "success", "content_type": content_type}

            # 有些场景会返回 200 + JSON 消息体
            if not self._is_zip_content(response.content):
                preview = self._safe_preview(response.content)
                hdrs = self._interesting_headers(dict(response.headers))
                json_body: Dict[str, Any] = {}
                try:
                    json_body = response.json()
                except Exception:
                    json_body = {}

                # 已确认场景：云端接口返回 {"message":"Inference success"} 但不返回结果文件
                if (
                    isinstance(json_body, dict)
                    and json_body.get("message") == "Inference success"
                    and str(response.headers.get("Nvcf-Status", "")).lower() == "fulfilled"
                ):
                    raise Exception(
                        "云端 VISTA3D 已完成推理，但当前响应未包含可下载分割文件。"
                        f"content_type={content_type}, headers={hdrs}, body_preview={preview}"
                    )

                # 尝试从 JSON / Headers 获取结果下载 URL（部分网关是异步结果模式）
                fetched_zip = await self._try_fetch_result_from_json_or_headers(
                    client=client,
                    json_data=json_body,
                    response_headers=dict(response.headers)
                )
                if fetched_zip:
                    return fetched_zip, {
                        "status": "success",
                        "content_type": "application/zip",
                        "source": "async_result_url"
                    }

                raise Exception(
                    "VISTA3D 返回内容不是 ZIP: "
                    f"content_type={content_type}, headers={hdrs}, body_preview={preview}"
                )
    
    async def segment_from_file(
        self,
        file_path: str,
        class_labels: Optional[List[int]] = None
    ) -> Tuple[bytes, Dict[str, Any]]:
        """
        从本地文件分割
        
        Args:
            file_path: 本地 NIfTI 文件路径
            class_labels: 指定器官标签列表
            
        Returns:
            (zip_content, metadata)
        """
        print(f"[VISTA3D] 准备分割文件: {file_path}")

        if self.mode == "local" and self._is_local_multipart_infer():
            return await self._segment_via_local_upload(file_path, class_labels)

        demo_url = "https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-1.nii.gz"
        print(f"[VISTA3D] 云端模式: 本地文件仍走演示 URL（未接 Assets 直传）: {demo_url}")
        return await self.segment_from_url(demo_url, class_labels)
    
    async def interactive_segment(
        self,
        image_url: str,
        points: List[List[float]],
        point_labels: List[int],
        existing_mask: Optional[str] = None
    ) -> Tuple[bytes, Dict[str, Any]]:
        """
        交互式分割 - 基于用户点击
        
        Args:
            image_url: 图像 URL
            points: 点击坐标 [[x,y,z], ...]
            point_labels: 点标签 (1=前景, 0=背景)
            existing_mask: 已有分割结果 URL (用于迭代)
            
        Returns:
            (zip_content, metadata)
        """
        # 将浮点坐标转换为整数（体素坐标必须是整数）
        int_points = [[int(round(p[0])), int(round(p[1])), int(round(p[2]))] for p in points]
        
        # NVIDIA API 格式: points 和 point_labels 需要放在顶层
        data = {
            "image": image_url,
            "points": int_points,
            "point_labels": point_labels
        }
        
        print(f"[VISTA3D] 交互式分割请求: image={image_url[:60]}..., points={int_points}, labels={point_labels}")
        
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            response = await client.post(
                self.api_url,
                json=data,
                headers=self._get_headers()
            )
            
            if response.status_code == 200:
                print(f"[VISTA3D] 交互式分割成功，响应大小: {len(response.content)} bytes")
                return response.content, {"status": "success"}
            else:
                raise Exception(f"VISTA3D API error: {response.status_code} - {response.text}")
    
    def extract_results(
        self, 
        zip_content: bytes, 
        output_dir: str
    ) -> Dict[str, str]:
        """
        解压分割结果
        
        Args:
            zip_content: ZIP 文件内容
            output_dir: 输出目录
            
        Returns:
            提取的文件路径字典
        """
        os.makedirs(output_dir, exist_ok=True)
        
        # 写入临时 ZIP 文件
        zip_path = os.path.join(output_dir, "result.zip")
        with open(zip_path, "wb") as f:
            f.write(zip_content)
        
        # 解压
        extracted_files = {}
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for name in zf.namelist():
                zf.extract(name, output_dir)
                extracted_files[name] = os.path.join(output_dir, name)
        
        return extracted_files


# 单例客户端
vista3d_client = VISTA3DClient()

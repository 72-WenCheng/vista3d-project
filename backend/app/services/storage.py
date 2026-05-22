"""
体数据存储管理
"""

import os
import json
import uuid
from typing import Dict, Any, Optional, List
from datetime import datetime
import numpy as np
from pathlib import Path

from app.core.config import settings
from app.utils.volume_utils import load_volume, load_nrrd


class VolumeStore:
    """体数据存储管理器"""
    
    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.results_dir = Path(settings.RESULTS_DIR)
        self._metadata_cache: Dict[str, Dict] = {}
    
    def _get_volume_dir(self, volume_id: str) -> Path:
        """获取体数据目录"""
        return self.upload_dir / volume_id
    
    def _get_mask_dir(self, mask_id: str) -> Path:
        """获取分割结果目录"""
        return self.results_dir / mask_id
    
    def save_uploaded_file(
        self,
        file_content: bytes,
        filename: str
    ) -> Dict[str, Any]:
        """
        保存上传的文件
        
        Returns:
            包含 volume_id 和元数据的字典
        """
        volume_id = str(uuid.uuid4())
        volume_dir = self._get_volume_dir(volume_id)
        volume_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存原始文件
        file_path = volume_dir / filename
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # 加载并提取元数据
        try:
            data, metadata = load_volume(str(file_path))
            metadata["volume_id"] = volume_id
            metadata["filename"] = filename
            metadata["file_path"] = str(file_path)
            metadata["size_bytes"] = len(file_content)
            metadata["created_at"] = datetime.now().isoformat()
            metadata["masks"] = []  # 关联的分割结果
        except Exception as e:
            metadata = {
                "volume_id": volume_id,
                "filename": filename,
                "file_path": str(file_path),
                "size_bytes": len(file_content),
                "created_at": datetime.now().isoformat(),
                "error": str(e),
                "masks": []
            }
        
        # 保存元数据
        meta_path = volume_dir / "metadata.json"
        with open(meta_path, "w") as f:
            json.dump(metadata, f, indent=2, default=str)
        
        self._metadata_cache[volume_id] = metadata
        
        return metadata
    
    def get_volume_metadata(self, volume_id: str) -> Optional[Dict[str, Any]]:
        """获取体数据元数据"""
        if volume_id in self._metadata_cache:
            return self._metadata_cache[volume_id]
        
        meta_path = self._get_volume_dir(volume_id) / "metadata.json"
        if meta_path.exists():
            with open(meta_path) as f:
                metadata = json.load(f)
                self._metadata_cache[volume_id] = metadata
                return metadata
        
        return None
    
    def update_volume_metadata(self, volume_id: str, updates: Dict[str, Any]) -> bool:
        """更新体数据元数据"""
        metadata = self.get_volume_metadata(volume_id)
        if not metadata:
            return False
        
        # 更新缓存
        metadata.update(updates)
        self._metadata_cache[volume_id] = metadata
        
        # 更新磁盘文件
        meta_path = self._get_volume_dir(volume_id) / "metadata.json"
        with open(meta_path, "w") as f:
            json.dump(metadata, f, indent=2, default=str)
        
        return True
    
    def get_volume_data(self, volume_id: str) -> Optional[np.ndarray]:
        """加载体数据"""
        metadata = self.get_volume_metadata(volume_id)
        if metadata and "file_path" in metadata:
            data, _ = load_volume(metadata["file_path"])
            return data
        return None
    
    def get_volume_file_path(self, volume_id: str) -> Optional[str]:
        """获取体数据文件路径"""
        metadata = self.get_volume_metadata(volume_id)
        if metadata:
            return metadata.get("file_path")
        return None
    
    def save_segmentation_result(
        self,
        volume_id: str,
        zip_content: bytes,
        processing_time: float,
        requested_labels: Optional[List[int]] = None
    ) -> Dict[str, Any]:
        """
        保存分割结果
        
        Returns:
            分割结果元数据
        """
        mask_id = str(uuid.uuid4())
        mask_dir = self._get_mask_dir(mask_id)
        mask_dir.mkdir(parents=True, exist_ok=True)
        
        # 先保存原始响应
        raw_path = mask_dir / "result.bin"
        with open(raw_path, "wb") as f:
            f.write(zip_content)

        # 识别返回格式并落盘
        import zipfile
        mask_files: List[Path] = []
        if len(zip_content) >= 2 and zip_content[:2] == b"PK":
            zip_path = mask_dir / "result.zip"
            with open(zip_path, "wb") as f:
                f.write(zip_content)
            with zipfile.ZipFile(zip_path, 'r') as zf:
                zf.extractall(mask_dir)
            mask_files = list(mask_dir.glob("*.nrrd")) + list(mask_dir.glob("*.nii*"))
        elif len(zip_content) >= 2 and zip_content[:2] == b"\x1f\x8b":
            # 官方 output=.nii.gz 场景
            nii_path = mask_dir / "segmentation.nii.gz"
            with open(nii_path, "wb") as f:
                f.write(zip_content)
            mask_files = [nii_path]
        else:
            raw_preview = zip_content[:300].decode("utf-8", errors="replace")
            raise Exception(
                "分割结果既不是 ZIP，也不是 NIfTI(.nii.gz) 二进制。"
                f"原始内容预览: {raw_preview}"
            )
        
        # 分析分割结果
        classes_found = []
        mask_file_path = None
        
        if mask_files:
            mask_file_path = str(mask_files[0])
            try:
                if mask_file_path.endswith('.nrrd'):
                    mask_data, _ = load_nrrd(mask_file_path)
                else:
                    mask_data, _ = load_volume(mask_file_path)
                
                # 统计类别
                unique_labels = np.unique(mask_data)
                from app.services.vista3d_client import ORGAN_LABELS
                
                for label in unique_labels:
                    if label > 0:  # 排除背景
                        label_int = int(label)
                        if label_int in ORGAN_LABELS:
                            info = ORGAN_LABELS[label_int]
                            classes_found.append({
                                "label": label_int,
                                "name": info["name"],
                                "name_cn": info["name_cn"],
                                "voxel_count": int(np.sum(mask_data == label))
                            })
                        else:
                            classes_found.append({
                                "label": label_int,
                                "name": f"class_{label_int}",
                                "voxel_count": int(np.sum(mask_data == label))
                            })
            except Exception as e:
                print(f"Error analyzing mask: {e}")
        
        # 如果指定了请求标签，只保留这些标签的类别
        missing_labels = []
        if requested_labels:
            from app.services.vista3d_client import ORGAN_LABELS
            found_label_set = set(c["label"] for c in classes_found)
            for label in requested_labels:
                if label not in found_label_set:
                    label_info = ORGAN_LABELS.get(label, {"name": f"class_{label}", "name_cn": f"类别{label}"})
                    missing_labels.append({
                        "label": label,
                        "name": label_info.get("name", f"class_{label}"),
                        "name_cn": label_info.get("name_cn", f"类别{label}")
                    })
            classes_found = [c for c in classes_found if c["label"] in requested_labels]
        
        # 元数据
        mask_metadata = {
            "mask_id": mask_id,
            "volume_id": volume_id,
            "mask_file": mask_file_path,
            "classes_found": classes_found,
            "classes_missing": missing_labels,  # 请求但未找到的器官
            "requested_labels": requested_labels,  # 保存请求的标签用于过滤显示
            "processing_time": processing_time,
            "created_at": datetime.now().isoformat()
        }
        
        # 保存元数据
        meta_path = mask_dir / "metadata.json"
        with open(meta_path, "w") as f:
            json.dump(mask_metadata, f, indent=2)
        
        # 更新体数据的关联
        volume_meta = self.get_volume_metadata(volume_id)
        if volume_meta:
            volume_meta["masks"].append(mask_id)
            vol_meta_path = self._get_volume_dir(volume_id) / "metadata.json"
            with open(vol_meta_path, "w") as f:
                json.dump(volume_meta, f, indent=2, default=str)
        
        return mask_metadata
    
    def get_mask_metadata(self, mask_id: str) -> Optional[Dict[str, Any]]:
        """获取分割结果元数据"""
        meta_path = self._get_mask_dir(mask_id) / "metadata.json"
        if meta_path.exists():
            with open(meta_path) as f:
                return json.load(f)
        return None
    
    def get_mask_data(self, mask_id: str) -> Optional[np.ndarray]:
        """加载分割结果数据"""
        metadata = self.get_mask_metadata(mask_id)
        if metadata and metadata.get("mask_file"):
            file_path = metadata["mask_file"]
            if file_path.endswith('.nrrd'):
                data, _ = load_nrrd(file_path)
            else:
                data, _ = load_volume(file_path)
            return data
        return None
    
    def list_volumes(self) -> List[Dict[str, Any]]:
        """列出所有体数据"""
        volumes = []
        if self.upload_dir.exists():
            for vol_dir in self.upload_dir.iterdir():
                if vol_dir.is_dir():
                    meta = self.get_volume_metadata(vol_dir.name)
                    if meta:
                        volumes.append(meta)
        return volumes
    
    def delete_volume(self, volume_id: str) -> bool:
        """删除体数据及其分割结果"""
        import shutil
        
        # 删除关联的分割结果
        metadata = self.get_volume_metadata(volume_id)
        if metadata:
            for mask_id in metadata.get("masks", []):
                mask_dir = self._get_mask_dir(mask_id)
                if mask_dir.exists():
                    shutil.rmtree(mask_dir)
        
        # 删除体数据
        volume_dir = self._get_volume_dir(volume_id)
        if volume_dir.exists():
            shutil.rmtree(volume_dir)
            if volume_id in self._metadata_cache:
                del self._metadata_cache[volume_id]
            return True
        
        return False


# 单例存储管理器
volume_store = VolumeStore()

#!/usr/bin/env python3
"""
VISTA3D 云端 API 客户端
使用 NVIDIA 托管的 API 进行 CT 影像分割（无需本地 GPU）
"""

import requests
import zipfile
import os
from pathlib import Path

# NVIDIA API 配置
API_KEY = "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"
CLOUD_API_URL = "https://health.api.nvidia.com/v1/medicalimaging/nvidia/vista-3d"

# 本地部署 API（如果你有 NVIDIA GPU 服务器）
LOCAL_API_URL = "http://localhost:8000/v1/vista3d/inference"


def segment_from_url(image_url: str, output_dir: str = "output", use_cloud: bool = True):
    """
    从 URL 加载 NIfTI 图像并进行分割
    
    Args:
        image_url: NIfTI 文件的 URL 地址
        output_dir: 输出目录
        use_cloud: 是否使用云端 API（True=云端，False=本地）
    """
    print(f"🔄 正在处理图像: {image_url}")
    
    data = {
        "image": image_url
    }
    
    if use_cloud:
        # 使用 NVIDIA 云端 API
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "Accept": "application/zip"
        }
        url = CLOUD_API_URL
        print("☁️ 使用 NVIDIA 云端 API...")
    else:
        # 使用本地部署的 API
        headers = {
            "Content-Type": "application/json"
        }
        url = LOCAL_API_URL
        print("🖥️ 使用本地 API...")
    
    try:
        response = requests.post(url, json=data, headers=headers, timeout=300)
        
        if response.status_code == 200:
            # 保存并解压结果
            os.makedirs(output_dir, exist_ok=True)
            zip_path = os.path.join(output_dir, "segmentation_result.zip")
            
            with open(zip_path, "wb") as f:
                f.write(response.content)
            
            # 解压
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(output_dir)
            
            print(f"✅ 分割完成! 结果保存在: {output_dir}/")
            print("📁 输出文件:")
            for file in Path(output_dir).iterdir():
                print(f"   - {file.name}")
            
            return True
        else:
            print(f"❌ 请求失败: {response.status_code}")
            print(f"   错误信息: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print("❌ 请求超时，请稍后重试")
        return False
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")
        return False


def segment_with_prompts(image_url: str, prompts: dict, output_dir: str = "output"):
    """
    使用提示（器官类别或点击点）进行交互式分割
    
    Args:
        image_url: NIfTI 文件 URL
        prompts: 分割提示，例如:
                 {"label_prompt": [1, 2, 3]}  # 按器官标签
                 {"points": [[x,y,z]], "point_labels": [1]}  # 按点击位置
        output_dir: 输出目录
    """
    print(f"🔄 交互式分割: {image_url}")
    print(f"📝 提示参数: {prompts}")
    
    data = {
        "image": image_url,
        **prompts
    }
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/zip"
    }
    
    try:
        response = requests.post(CLOUD_API_URL, json=data, headers=headers, timeout=300)
        
        if response.status_code == 200:
            os.makedirs(output_dir, exist_ok=True)
            zip_path = os.path.join(output_dir, "segmentation_result.zip")
            
            with open(zip_path, "wb") as f:
                f.write(response.content)
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(output_dir)
            
            print(f"✅ 交互式分割完成! 结果保存在: {output_dir}/")
            return True
        else:
            print(f"❌ 请求失败: {response.status_code}")
            print(f"   错误信息: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")
        return False


# ==================== 支持的器官标签列表 ====================
ORGAN_LABELS = {
    1: "spleen",           # 脾脏
    2: "kidney_right",     # 右肾
    3: "kidney_left",      # 左肾
    4: "gallbladder",      # 胆囊
    5: "liver",            # 肝脏
    6: "stomach",          # 胃
    7: "pancreas",         # 胰腺
    8: "adrenal_right",    # 右肾上腺
    9: "adrenal_left",     # 左肾上腺
    10: "lung_upper_left", # 左肺上叶
    11: "lung_lower_left", # 左肺下叶
    12: "lung_upper_right",# 右肺上叶
    13: "lung_middle_right",# 右肺中叶
    14: "lung_lower_right",# 右肺下叶
    # ... 更多器官标签（完整列表有 117+ 种）
}


if __name__ == "__main__":
    # 示例：使用 NVIDIA 提供的示例 CT 图像进行测试
    test_image_url = "https://assets.ngc.nvidia.com/products/api-catalog/vista3d/example-1.nii.gz"
    
    print("=" * 60)
    print("🏥 VISTA3D 医学影像分割测试")
    print("=" * 60)
    
    # 方式1: 自动分割所有器官
    print("\n📌 测试1: 自动分割所有器官")
    segment_from_url(test_image_url, output_dir="output_auto", use_cloud=True)
    
    # 方式2: 指定器官分割（例如：肝脏=5, 脾脏=1）
    print("\n📌 测试2: 指定器官分割（肝脏和脾脏）")
    segment_with_prompts(
        test_image_url,
        prompts={"label_prompt": [1, 5]},  # 脾脏和肝脏
        output_dir="output_organs"
    )
    
    print("\n" + "=" * 60)
    print("✅ 测试完成!")
    print("=" * 60)

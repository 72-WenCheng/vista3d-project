# VISTA3D 医学影像分割项目

## 项目概述

基于 NVIDIA VISTA3D 的 3D CT 医学影像分割系统，支持：
- 🏥 117+ 种解剖结构自动分割
- 🖱️ 交互式点击引导分割
- 📊 三视图（Axial/Coronal/Sagittal）可视化

## ⚠️ 硬件要求

| 组件 | 本地部署要求 | 云端 API |
|------|------------|---------|
| GPU | NVIDIA RTX 3090+ (24GB VRAM) | 无需 GPU ✅ |
| CUDA | 12.0+ | 不需要 |
| Docker | 24.0+ + NVIDIA Container Toolkit | 不需要 |

> **注意**: Apple Silicon Mac (M1/M2/M3) 不支持本地部署，请使用云端 API。

## 快速开始

### 方案 A: 使用云端 API（推荐，无需 GPU）

```bash
# 安装依赖
pip install requests

# 运行测试
python vista3d_cloud_client.py
```

### 方案 B: 本地部署（需要 NVIDIA GPU 服务器）

```bash
# 1. 确保有 NVIDIA GPU 和 Docker
nvidia-smi  # 检查 GPU

# 2. 运行部署脚本
chmod +x deploy_vista3d.sh
./deploy_vista3d.sh

# 3. 测试本地 API
python vista3d_cloud_client.py --local
```

## API 使用示例

### 自动分割所有器官

```python
from vista3d_cloud_client import segment_from_url

segment_from_url(
    "https://your-server.com/ct_scan.nii.gz",
    output_dir="results",
    use_cloud=True  # 使用云端 API
)
```

### 指定器官分割

```python
from vista3d_cloud_client import segment_with_prompts

# 只分割肝脏(5)和脾脏(1)
segment_with_prompts(
    "https://your-server.com/ct_scan.nii.gz",
    prompts={"label_prompt": [1, 5]},
    output_dir="liver_spleen_result"
)
```

### 交互式点击分割

```python
# 通过 3D 坐标点击来分割感兴趣区域
segment_with_prompts(
    "https://your-server.com/ct_scan.nii.gz",
    prompts={
        "points": [[100, 150, 50]],  # [x, y, z] 坐标
        "point_labels": [1]           # 1=前景, 0=背景
    },
    output_dir="interactive_result"
)
```

## 支持的器官标签

| 标签 ID | 器官名称 | 标签 ID | 器官名称 |
|--------|---------|--------|---------|
| 1 | 脾脏 (Spleen) | 5 | 肝脏 (Liver) |
| 2 | 右肾 (Kidney Right) | 6 | 胃 (Stomach) |
| 3 | 左肾 (Kidney Left) | 7 | 胰腺 (Pancreas) |
| 4 | 胆囊 (Gallbladder) | 10-14 | 肺叶 (Lung Lobes) |

> 完整列表包含 117+ 种解剖结构，参见 NVIDIA 官方文档。

## 文件说明

```
vista3d-project/
├── vista3d_cloud_client.py  # 云端 API 客户端
├── deploy_vista3d.sh        # 本地部署脚本（需 NVIDIA GPU）
├── requirements.txt         # Python 依赖
└── README.md               # 本文件
```

## 参考链接

- [NVIDIA VISTA3D 官方文档](https://build.nvidia.com/nvidia/vista-3d)
- [VISTA3D API 参考](https://build.nvidia.com/nvidia/vista-3d/api)
- [NGC 容器注册表](https://catalog.ngc.nvidia.com/orgs/nim/teams/nvidia/containers/vista3d)

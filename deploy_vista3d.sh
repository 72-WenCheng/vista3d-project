#!/bin/bash
# VISTA3D 部署脚本
# 注意：此脚本需要在有 NVIDIA GPU 的 Linux 服务器上运行

echo "=========================================="
echo "  VISTA3D NIM 部署脚本"
echo "=========================================="

# 步骤 1: 设置 API Key
export NGC_API_KEY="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"
echo "✅ NGC_API_KEY 已设置"

# 步骤 2: 创建缓存目录
export LOCAL_NIM_CACHE=~/.cache/nim
mkdir -p $LOCAL_NIM_CACHE
echo "✅ 缓存目录已创建: $LOCAL_NIM_CACHE"

# 步骤 3: 检查 Docker 和 NVIDIA 运行时
echo ""
echo "🔍 检查环境..."

if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装，请先安装 Docker"
    exit 1
fi
echo "✅ Docker 已安装"

if ! docker info 2>/dev/null | grep -q "nvidia"; then
    echo "⚠️ 警告: 未检测到 NVIDIA Container Toolkit"
    echo "   请参考: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html"
fi

# 检查 GPU
if command -v nvidia-smi &> /dev/null; then
    echo "✅ NVIDIA GPU 检测:"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
else
    echo "❌ 未检测到 NVIDIA GPU (nvidia-smi 不可用)"
    echo "   VISTA3D 需要 NVIDIA GPU 才能运行"
    exit 1
fi

# 步骤 4: 登录 NGC
echo ""
echo "🔐 登录 NVIDIA NGC..."
echo $NGC_API_KEY | docker login nvcr.io --username '$oauthtoken' --password-stdin

# 步骤 5: 拉取并运行 VISTA3D 容器
echo ""
echo "🚀 启动 VISTA3D NIM 容器..."
docker run -d --name vista3d \
    --runtime=nvidia \
    -e CUDA_VISIBLE_DEVICES=0 \
    --shm-size=8G \
    -p 8000:8000 \
    -v $LOCAL_NIM_CACHE:/opt/nim/.cache \
    -e NGC_API_KEY=$NGC_API_KEY \
    nvcr.io/nim/nvidia/vista3d:latest

if [ $? -eq 0 ]; then
    echo "✅ VISTA3D 容器已启动"
    echo ""
    echo "⏳ 等待服务就绪（首次启动可能需要几分钟下载模型）..."
    
    # 等待服务就绪
    for i in {1..60}; do
        response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/v1/health/ready 2>/dev/null)
        if [ "$response" = "200" ]; then
            echo ""
            echo "✅ VISTA3D 服务已就绪!"
            echo "   API 地址: http://localhost:8000"
            echo "   健康检查: http://localhost:8000/v1/health/ready"
            exit 0
        fi
        echo -n "."
        sleep 10
    done
    
    echo ""
    echo "⚠️ 服务启动超时，请手动检查容器日志:"
    echo "   docker logs vista3d"
else
    echo "❌ 容器启动失败"
    exit 1
fi

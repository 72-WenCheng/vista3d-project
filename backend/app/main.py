"""
VISTA3D Medical Imaging API
FastAPI 后端服务 - 支持 3D CT 影像分割
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
import os
import time
import uuid
from pathlib import Path

from app.routers import upload, segment, volume, export
from app.core.config import settings

# 前端静态文件目录
FRONTEND_DIST = Path(__file__).parent.parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时创建必要目录
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.RESULTS_DIR, exist_ok=True)
    print(f"📁 上传目录: {settings.UPLOAD_DIR}")
    print(f"📁 结果目录: {settings.RESULTS_DIR}")
    print(f"🔗 VISTA3D API: {settings.VISTA3D_API_URL}")
    yield
    # 关闭时清理（如需要）
    print("👋 服务已关闭")


app = FastAPI(
    title="VISTA3D Medical Imaging API",
    description="""
    ## 3D 医学影像分割服务
    
    基于 NVIDIA VISTA3D 的交互式医学影像分割 API，支持：
    
    - 🏥 **自动分割**: 117+ 种解剖结构自动识别
    - 🖱️ **交互式分割**: 点击引导的精细化分割
    - 📊 **三视图切片**: Axial / Coronal / Sagittal
    - 📦 **结果导出**: NIfTI / NRRD / STL 格式
    
    > ⚠️ 仅供教学、研究用途，非临床诊断用途
    """,
    version="1.0.0",
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    request.state.request_id = request_id
    start = time.time()
    method = request.method
    path = request.url.path
    query = request.url.query
    query_text = f"?{query}" if query else ""
    client = request.client.host if request.client else "unknown"
    print(f"[REQ {request_id}] -> {method} {path}{query_text} from={client}")
    try:
        response = await call_next(request)
        elapsed_ms = int((time.time() - start) * 1000)
        response.headers["X-Request-ID"] = request_id
        print(f"[REQ {request_id}] <- status={response.status_code} elapsed={elapsed_ms}ms")
        return response
    except Exception as e:
        elapsed_ms = int((time.time() - start) * 1000)
        print(f"[REQ {request_id}] !! unhandled_error elapsed={elapsed_ms}ms err={e}")
        raise

# 注册路由
app.include_router(upload.router, prefix="/api/v1", tags=["文件上传"])
app.include_router(segment.router, prefix="/api/v1", tags=["分割服务"])
app.include_router(volume.router, prefix="/api/v1", tags=["体数据"])
app.include_router(export.router, prefix="/api/v1", tags=["导出"])


@app.get("/api", tags=["健康检查"])
async def api_root():
    """API 根路径"""
    return {
        "service": "VISTA3D Medical Imaging API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/health", tags=["健康检查"])
async def health_check():
    """健康检查端点"""
    return {"status": "healthy"}


@app.get("/api/v1/classes", tags=["分割服务"])
async def get_segmentation_classes():
    """获取支持的分割类别列表"""
    from app.services.vista3d_client import ORGAN_LABELS
    return {
        "total": len(ORGAN_LABELS),
        "classes": ORGAN_LABELS
    }


# 托管前端静态文件（放在所有 API 路由之后）
if FRONTEND_DIST.exists():
    # 静态资源
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")
    
    # 根路径返回前端
    @app.get("/", tags=["前端"])
    async def serve_index():
        """返回前端首页"""
        return FileResponse(FRONTEND_DIST / "index.html")
    
    # 前端入口（SPA fallback）
    @app.get("/{full_path:path}", tags=["前端"])
    async def serve_frontend(full_path: str):
        """提供前端静态文件"""
        # 如果请求的是 API 路径，返回 404
        if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("openapi"):
            return {"detail": "Not Found"}
        
        # 尝试返回静态文件
        file_path = FRONTEND_DIST / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        
        # 否则返回 index.html（SPA 路由）
        return FileResponse(FRONTEND_DIST / "index.html")

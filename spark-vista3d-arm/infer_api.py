import shutil
import tempfile
from pathlib import Path
import time
import uuid
import logging
import torch
import numpy as np
import nibabel as nib
import pydicom
import nrrd
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from hugging_face_pipeline import HuggingFacePipelineHelper
# 模型目录（与 infer_test 保持一致）
BASE = Path(__file__).resolve().parent
MODEL_DIR = BASE / "model_repo" / "vista3d_pretrained_model"
app = FastAPI(title="VISTA3D local infer (upload)")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("vista3d-infer")
_pipeline = None
def get_pipeline():
    global _pipeline
    if _pipeline is None:
        device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
        logger.info("[startup] 初始化推理管线 device=%s model_dir=%s", device, MODEL_DIR)
        helper = HuggingFacePipelineHelper("vista3d")
        _pipeline = helper.init_pipeline(str(MODEL_DIR), device=device)
        logger.info("[startup] 推理管线初始化完成")
    return _pipeline
def _cleanup_dir(path: str) -> None:
    shutil.rmtree(path, ignore_errors=True)
def _to_nifti_if_needed(src_path: Path, work: Path) -> Path:
    """将输入规范化为 NIfTI 路径。"""
    name = src_path.name.lower()
    if name.endswith(".nii") or name.endswith(".nii.gz"):
        return src_path
    out_path = work / "normalized_input.nii.gz"
    if name.endswith(".nrrd"):
        data, header = nrrd.read(str(src_path))
        spacing = header.get("spacings", [1.0, 1.0, 1.0])
        sx = float(spacing[0]) if len(spacing) > 0 else 1.0
        sy = float(spacing[1]) if len(spacing) > 1 else 1.0
        sz = float(spacing[2]) if len(spacing) > 2 else 1.0
        affine = np.diag([sx, sy, sz, 1.0])
        img = nib.Nifti1Image(np.asarray(data, dtype=np.float32), affine=affine)
        nib.save(img, str(out_path))
        return out_path
    if name.endswith(".dcm"):
        ds = pydicom.dcmread(str(src_path), force=True)
        arr = ds.pixel_array.astype(np.float32)
        slope = float(getattr(ds, "RescaleSlope", 1.0))
        intercept = float(getattr(ds, "RescaleIntercept", 0.0))
        arr = arr * slope + intercept
        if arr.ndim == 2:
            arr = arr[..., np.newaxis]
        pixel_spacing = getattr(ds, "PixelSpacing", [1.0, 1.0])
        slice_thickness = float(getattr(ds, "SliceThickness", 1.0))
        sx = float(pixel_spacing[1]) if len(pixel_spacing) > 1 else 1.0
        sy = float(pixel_spacing[0]) if len(pixel_spacing) > 0 else 1.0
        sz = slice_thickness if slice_thickness > 0 else 1.0
        affine = np.diag([sx, sy, sz, 1.0])
        img = nib.Nifti1Image(arr, affine=affine)
        nib.save(img, str(out_path))
        return out_path
    raise HTTPException(status_code=400, detail="请上传 .nii/.nii.gz/.nrrd/.dcm")
@app.post("/infer")
async def infer(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    label_prompt: str = Form("3"),
):
    req_id = str(uuid.uuid4())[:8]
    total_start = time.time()
    try:
        labels = [int(x.strip()) for x in label_prompt.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(status_code=400, detail="label_prompt 格式错误，用逗号分隔整数，例如 3 或 1,5")
    if not labels:
        raise HTTPException(status_code=400, detail="至少提供一个 label_prompt（与官方模型卡一致）")
    name = file.filename or "input.nii.gz"
    logger.info("[infer][%s] start filename=%s labels=%s", req_id, name, labels)
    work = Path(tempfile.mkdtemp(prefix="vista3d_api_"))
    try:
        io_start = time.time()
        in_path = work / Path(name).name
        raw = await file.read()
        in_path.write_bytes(raw)
        in_path = in_path.resolve()
        logger.info("[infer][%s] upload_bytes=%d saved=%s", req_id, len(raw), in_path)
        convert_start = time.time()
        norm_path = _to_nifti_if_needed(in_path, work)
        logger.info(
            "[infer][%s] normalized_input=%s convert_elapsed=%.2fs io_elapsed=%.2fs",
            req_id,
            norm_path,
            time.time() - convert_start,
            time.time() - io_start,
        )
        out_root = work / "out"
        out_root.mkdir(parents=True, exist_ok=True)
        pipeline = get_pipeline()
        infer_start = time.time()
        user_inputs = [{"image": str(norm_path), "label_prompt": [[x] for x in labels]}]
        try:
            pipeline(user_inputs, output_dir=str(out_root))
        except Exception as e:
            msg = str(e).lower()
            if "nonetype" in msg or "default_collate" in msg or "unsupported type in collate" in msg:
                logger.warning("[infer][%s] 用户标签推理失败，触发兜底全器官重试: %s", req_id, e)
                pipeline([{"image": str(norm_path)}], output_dir=str(out_root))
            else:
                raise
        infer_elapsed = time.time() - infer_start
        stem = norm_path.name.replace(".nii.gz", "").replace(".nii", "")
        cand_dir = out_root / stem
        seg_gz = cand_dir / f"{stem}_seg.nii.gz"
        seg_plain = cand_dir / f"{stem}_seg.nii"
        if seg_gz.is_file():
            out_size = seg_gz.stat().st_size
            logger.info(
                "[infer][%s] success output=%s size=%d infer_elapsed=%.2fs total_elapsed=%.2fs",
                req_id, seg_gz, out_size, infer_elapsed, time.time() - total_start
            )
            background_tasks.add_task(_cleanup_dir, str(work))
            return FileResponse(
                path=str(seg_gz),
                filename=f"{stem}_seg.nii.gz",
                media_type="application/gzip",
            )
        if seg_plain.is_file():
            out_size = seg_plain.stat().st_size
            logger.info(
                "[infer][%s] success output=%s size=%d infer_elapsed=%.2fs total_elapsed=%.2fs",
                req_id, seg_plain, out_size, infer_elapsed, time.time() - total_start
            )
            background_tasks.add_task(_cleanup_dir, str(work))
            return FileResponse(
                path=str(seg_plain),
                filename=f"{stem}_seg.nii",
                media_type="application/octet-stream",
            )
        _cleanup_dir(str(work))
        raise HTTPException(status_code=500, detail=f"未找到输出，请检查: {cand_dir}")
    except HTTPException:
        logger.exception("[infer][%s] http_exception total_elapsed=%.2fs", req_id, time.time() - total_start)
        _cleanup_dir(str(work))
        raise
    except Exception as e:
        logger.exception("[infer][%s] unhandled_exception total_elapsed=%.2fs", req_id, time.time() - total_start)
        _cleanup_dir(str(work))
        raise HTTPException(status_code=500, detail=str(e)) from e
@app.get("/health")
async def health():
    return {"ok": True, "cuda": torch.cuda.is_available()}

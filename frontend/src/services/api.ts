/**
 * API 服务 - 与后端通信
 */

import axios from 'axios';
import type { 
  VolumeInfo, 
  SliceResponse, 
  SegmentationResult, 
  ViewPlane,
  OrganInfo 
} from '../types';

// 根据访问域名自动选择 API 地址
function getApiBase(): string {
  const hostname = window.location.hostname;
  
  // 如果是通过 cpolar 访问
  if (hostname.includes('cpolar.top') || hostname.includes('cpolar.cn')) {
    // 使用相对路径，通过 Vite 代理
    return '/api/v1';
  }
  
  // 如果是通过 Cloudflare Tunnel 访问
  if (hostname.includes('trycloudflare.com')) {
    return 'https://humanitarian-decimal-cultural-military.trycloudflare.com/api/v1';
  }
  
  // 本地开发使用代理
  return '/api/v1';
}

const API_BASE = getApiBase();

const DEFAULT_TIMEOUT_MS = 5 * 60 * 1000; // 普通请求 5 分钟
const UPLOAD_TIMEOUT_MS = 15 * 60 * 1000; // 上传请求 15 分钟
const SEGMENT_TIMEOUT_MS = 30 * 60 * 1000; // 分割请求 30 分钟
const EXAMPLE_TIMEOUT_MS = 10 * 60 * 1000; // 示例下载 10 分钟

const api = axios.create({
  baseURL: API_BASE,
  timeout: DEFAULT_TIMEOUT_MS,
});

export function getFriendlyErrorMessage(error: any, action: string = '请求'): string {
  const fallback = `${action}失败，请稍后重试`;

  if (!error) return fallback;

  const rawDetail =
    error?.response?.data?.detail ||
    error?.response?.data?.message ||
    error?.message ||
    '';
  const detail = String(rawDetail);
  const lower = detail.toLowerCase();
  const status = Number(error?.response?.status || 0);
  const code = String(error?.code || '').toLowerCase();

  if (status === 502 || status === 503 || status === 504) {
    return `${action}失败：推理服务暂时不可用（服务繁忙或未就绪），请稍后重试。`;
  }

  if (code.includes('econnaborted') || lower.includes('timeout') || status === 408) {
    return `${action}超时：Spark 推理耗时过长或暂时卡顿，请稍后重试。`;
  }

  if (
    lower.includes('all connection attempts failed') ||
    lower.includes('connecterror') ||
    lower.includes('connection refused') ||
    lower.includes('econnrefused') ||
    lower.includes('network error')
  ) {
    return `${action}失败：无法连接到 Spark 推理服务。请检查服务是否启动、地址是否正确、网络是否可达。`;
  }

  if (lower.includes('not found') || status === 404) {
    return `${action}失败：请求的资源不存在，请刷新后重试。`;
  }

  if (status >= 500) {
    return `${action}失败：服务端处理异常，请稍后重试。`;
  }

  return detail || fallback;
}

// ==================== 文件上传 ====================

export async function uploadVolume(file: File): Promise<VolumeInfo> {
  const formData = new FormData();
  formData.append('file', file);
  
  const response = await api.post<VolumeInfo>('/upload', formData, {
    timeout: UPLOAD_TIMEOUT_MS,
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  
  return response.data;
}

export async function uploadDicomSeries(files: File[]): Promise<VolumeInfo> {
  const formData = new FormData();
  files.forEach((f) => formData.append('files', f));

  const response = await api.post<VolumeInfo>('/upload-dicom-series', formData, {
    timeout: UPLOAD_TIMEOUT_MS,
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return response.data;
}

export async function loadExample(exampleId: string): Promise<VolumeInfo> {
  console.log('[API] loadExample 请求:', exampleId);
  console.log('[API] 请求 URL:', `${API_BASE}/load-example/${exampleId}`);
  
  try {
    const response = await api.post<VolumeInfo>(`/load-example/${exampleId}`, undefined, {
      timeout: EXAMPLE_TIMEOUT_MS,
    });
    console.log('[API] loadExample 响应:', response.data);
    return response.data;
  } catch (error: any) {
    console.error('[API] loadExample 错误:', error);
    console.error('[API] 错误响应:', error.response);
    throw new Error(getFriendlyErrorMessage(error, '示例下载'));
  }
}

export async function listExamples(): Promise<{ examples: Array<{ id: string; name: string; name_cn: string; url: string }> }> {
  const response = await api.get('/examples');
  return response.data;
}

export async function listVolumes(): Promise<VolumeInfo[]> {
  const response = await api.get<{ total: number; volumes: VolumeInfo[] }>('/volumes');
  return response.data.volumes;
}

export async function getVolumeInfo(volumeId: string): Promise<VolumeInfo> {
  const response = await api.get<VolumeInfo>(`/volumes/${volumeId}`);
  return response.data;
}

export async function deleteVolume(volumeId: string): Promise<void> {
  await api.delete(`/volumes/${volumeId}`);
}

// ==================== 切片获取 ====================

export async function getSlice(
  volumeId: string,
  plane: ViewPlane,
  index: number,
  maskId?: string,
  windowPreset?: string,
  windowCenter?: number,
  windowWidth?: number,
  visibleLabels?: number[]
): Promise<SliceResponse> {
  const params = new URLSearchParams({
    plane,
    index: String(index),
  });
  
  if (maskId) params.append('mask_id', maskId);
  if (windowPreset) params.append('window_preset', windowPreset);
  if (windowCenter !== undefined) params.append('window_center', String(windowCenter));
  if (windowWidth !== undefined) params.append('window_width', String(windowWidth));
  if (visibleLabels && visibleLabels.length > 0) {
    params.append('visible_labels', visibleLabels.join(','));
  }
  
  const response = await api.get<SliceResponse>(
    `/volume/${volumeId}/slice?${params.toString()}`
  );
  
  return response.data;
}

export async function getVolumeDimensions(
  volumeId: string
): Promise<{ axial: number; coronal: number; sagittal: number }> {
  const response = await api.get<{
    volume_id: string;
    shape: number[];
    slices: { axial: number; coronal: number; sagittal: number };
  }>(`/volume/${volumeId}/dimensions`);
  
  return response.data.slices;
}

// ==================== 分割服务 ====================

export async function autoSegment(
  volumeId: string,
  classLabels?: number[]
): Promise<SegmentationResult> {
  try {
    const response = await api.post<SegmentationResult>('/segment/auto', {
      volume_id: volumeId,
      class_labels: classLabels,
    }, {
      timeout: SEGMENT_TIMEOUT_MS,
    });
    return response.data;
  } catch (error: any) {
    throw new Error(getFriendlyErrorMessage(error, '自动分割'));
  }
}

export async function interactiveSegment(
  volumeId: string,
  points: { x: number; y: number; z: number }[],
  pointLabels: number[],
  existingMaskId?: string
): Promise<SegmentationResult> {
  try {
    const response = await api.post<SegmentationResult>('/segment/interactive', {
      volume_id: volumeId,
      points: points.map(p => [p.x, p.y, p.z]),
      point_labels: pointLabels,
      existing_mask_id: existingMaskId,
    }, {
      timeout: SEGMENT_TIMEOUT_MS,
    });
    return response.data;
  } catch (error: any) {
    throw new Error(getFriendlyErrorMessage(error, '交互分割'));
  }
}

export async function demoSegment(): Promise<{
  status: string;
  processing_time: number;
  result_size_bytes: number;
}> {
  const response = await api.get('/segment/demo');
  return response.data;
}

export async function getSegmentationInfo(maskId: string): Promise<SegmentationResult> {
  const response = await api.get<SegmentationResult>(`/segment/${maskId}`);
  return response.data;
}

// ==================== 类别信息 ====================

export async function getSegmentationClasses(): Promise<{
  total: number;
  classes: Record<string, OrganInfo>;
}> {
  const response = await api.get('/classes');
  return response.data;
}

// ==================== 窗宽窗位 ====================

export async function getWindowPresets(): Promise<{
  presets: Record<string, { center: number; width: number }>;
}> {
  const response = await api.get('/windows');
  return response.data;
}

// ==================== 导出 ====================

export async function exportSegmentation(
  maskId: string,
  format: 'nifti' | 'nrrd' | 'stl',
  classLabels?: number[]
): Promise<{ download_url: string; filename: string }> {
  const response = await api.post('/export', {
    mask_id: maskId,
    format,
    class_labels: classLabels,
  });
  
  return response.data;
}

export async function get3DPreview(maskId: string): Promise<{
  mask_id: string;
  meshes: Record<number, {
    name: string;
    name_cn: string;
    vertices: number[][];
    faces: number[][];
  }>;
}> {
  const response = await api.get(`/export/${maskId}/preview`);
  return response.data;
}

export default api;

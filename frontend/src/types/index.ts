/**
 * TypeScript 类型定义
 */

// 视图平面类型
export type ViewPlane = 'axial' | 'coronal' | 'sagittal';

// 导出格式
export type ExportFormat = 'nifti' | 'nrrd' | 'stl';

// 体数据信息
export interface VolumeInfo {
  volume_id: string;
  filename: string;
  dimensions: [number, number, number];
  spacing: [number, number, number];
  size_bytes: number;
  created_at: string;
  masks: string[];
}

// 切片响应
export interface SliceResponse {
  image_base64: string;
  mask_base64?: string;
  slice_index: number;
  total_slices: number;
  plane: ViewPlane;
}

// 器官/类别信息
export interface OrganInfo {
  label: number;
  name: string;
  name_cn: string;
  category: string;
  voxel_count?: number;
  visible?: boolean;
  color?: string;
}

// 分割结果
export interface SegmentationResult {
  mask_id: string;
  volume_id: string;
  classes_found: OrganInfo[];
  classes_missing?: OrganInfo[];  // 请求但未在结果中找到的器官
  processing_time: number;
  created_at: string;
}

// 交互式分割点
export interface SegmentationPoint {
  x: number;
  y: number;
  z: number;
  label: 0 | 1; // 0=背景, 1=前景
}

// 窗宽窗位预设
export interface WindowPreset {
  name: string;
  center: number;
  width: number;
}

// 工具类型
export type ToolType = 
  | 'pan'
  | 'zoom'
  | 'window'
  | 'crosshair'
  | 'point'
  | 'brush'
  | 'eraser';

// 应用状态
export interface AppState {
  // 当前加载的体数据
  currentVolume: VolumeInfo | null;
  
  // 当前分割结果
  currentMask: SegmentationResult | null;
  
  // 各平面当前切片索引
  sliceIndices: {
    axial: number;
    coronal: number;
    sagittal: number;
  };
  
  // 窗宽窗位
  window: {
    center: number;
    width: number;
  };
  
  // 当前激活的工具
  activeTool: ToolType;
  
  // 交互式分割点
  segmentationPoints: SegmentationPoint[];
  
  // 可见的器官类别
  visibleOrgans: Set<number>;
  
  // 加载状态
  isLoading: boolean;
  loadingMessage: string;
  
  // 错误信息
  error: string | null;
}

// API 响应
export interface ApiResponse<T> {
  data?: T;
  error?: string;
  status: number;
}

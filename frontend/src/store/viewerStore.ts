/**
 * Zustand 状态管理
 */

import { create } from 'zustand';
import type { 
  VolumeInfo, 
  SegmentationResult, 
  ToolType, 
  SegmentationPoint,
  OrganInfo
} from '../types';

interface ViewerState {
  // 体数据
  currentVolume: VolumeInfo | null;
  setCurrentVolume: (volume: VolumeInfo | null) => void;
  
  // 分割结果
  currentMask: SegmentationResult | null;
  setCurrentMask: (mask: SegmentationResult | null) => void;
  
  // 切片索引
  sliceIndices: { axial: number; coronal: number; sagittal: number };
  setSliceIndex: (plane: 'axial' | 'coronal' | 'sagittal', index: number) => void;
  
  // 维度信息
  dimensions: { axial: number; coronal: number; sagittal: number };
  setDimensions: (dims: { axial: number; coronal: number; sagittal: number }) => void;
  
  // 窗宽窗位
  windowSettings: { center: number; width: number };
  setWindowSettings: (center: number, width: number) => void;
  windowPreset: string | null;
  setWindowPreset: (preset: string | null) => void;
  
  // 工具
  activeTool: ToolType;
  setActiveTool: (tool: ToolType) => void;
  
  // 交互式分割点
  segmentationPoints: SegmentationPoint[];
  addSegmentationPoint: (point: SegmentationPoint) => void;
  removeSegmentationPoint: (index: number) => void;
  clearSegmentationPoints: () => void;

  // 可见器官
  visibleOrgans: Set<number>;
  toggleOrganVisibility: (label: number) => void;
  setAllOrgansVisible: (visible: boolean) => void;
  
  // 器官列表
  organList: OrganInfo[];
  setOrganList: (organs: OrganInfo[]) => void;
  
  // 十字线位置
  crosshairPosition: { x: number; y: number; z: number } | null;
  setCrosshairPosition: (pos: { x: number; y: number; z: number } | null) => void;
  
  // 显示设置
  showMask: boolean;
  setShowMask: (show: boolean) => void;
  maskOpacity: number;
  setMaskOpacity: (opacity: number) => void;
  
  // 重置
  reset: () => void;
}

const initialState = {
  currentVolume: null,
  currentMask: null,
  sliceIndices: { axial: 0, coronal: 0, sagittal: 0 },
  dimensions: { axial: 0, coronal: 0, sagittal: 0 },
  windowSettings: { center: 40, width: 400 },
  windowPreset: 'abdomen',
  activeTool: 'pan' as ToolType,
  segmentationPoints: [],
  visibleOrgans: new Set<number>(),
  organList: [],
  crosshairPosition: null,
  showMask: true,
  maskOpacity: 0.5,
};

export const useViewerStore = create<ViewerState>((set, _get) => ({
  ...initialState,
  
  setCurrentVolume: (volume) => set({ currentVolume: volume }),
  
  setCurrentMask: (mask) => {
    if (mask) {
      // 设置所有检测到的器官为可见
      const visibleOrgans = new Set(mask.classes_found.map(c => c.label));
      set({ 
        currentMask: mask, 
        visibleOrgans,
        organList: mask.classes_found.map(c => ({ ...c, visible: true }))
      });
    } else {
      set({ currentMask: mask, visibleOrgans: new Set(), organList: [] });
    }
  },
  
  setSliceIndex: (plane, index) => set((state) => ({
    sliceIndices: { ...state.sliceIndices, [plane]: index }
  })),
  
  setDimensions: (dims) => set({ 
    dimensions: dims,
    sliceIndices: {
      axial: Math.floor(dims.axial / 2),
      coronal: Math.floor(dims.coronal / 2),
      sagittal: Math.floor(dims.sagittal / 2),
    }
  }),
  
  setWindowSettings: (center, width) => set({ 
    windowSettings: { center, width },
    windowPreset: null
  }),
  
  setWindowPreset: (preset) => set({ windowPreset: preset }),
  
  setActiveTool: (tool) => set({ activeTool: tool }),
  
  addSegmentationPoint: (point) => set((state) => ({
    segmentationPoints: [...state.segmentationPoints, point]
  })),
  
  removeSegmentationPoint: (index) => set((state) => ({
    segmentationPoints: state.segmentationPoints.filter((_, i) => i !== index)
  })),
  
  clearSegmentationPoints: () => set({ segmentationPoints: [] }),
  
  toggleOrganVisibility: (label) => set((state) => {
    const newSet = new Set(state.visibleOrgans);
    if (newSet.has(label)) {
      newSet.delete(label);
    } else {
      newSet.add(label);
    }
    return { 
      visibleOrgans: newSet,
      organList: state.organList.map(o => 
        o.label === label ? { ...o, visible: !o.visible } : o
      )
    };
  }),
  
  setAllOrgansVisible: (visible) => set((state) => ({
    visibleOrgans: visible 
      ? new Set(state.organList.map(o => o.label))
      : new Set(),
    organList: state.organList.map(o => ({ ...o, visible }))
  })),
  
  setOrganList: (organs) => set({ organList: organs }),
  
  setCrosshairPosition: (pos) => set({ crosshairPosition: pos }),
  
  setShowMask: (show) => set({ showMask: show }),
  
  setMaskOpacity: (opacity) => set({ maskOpacity: opacity }),
  
  reset: () => set(initialState),
}));

// 加载状态管理
interface LoadingState {
  isLoading: boolean;
  message: string;
  progress: number;
  startedAt: number | null;
  setLoading: (loading: boolean, message?: string) => void;
  setProgress: (progress: number) => void;
}

export const useLoadingStore = create<LoadingState>((set) => ({
  isLoading: false,
  message: '',
  progress: 0,
  startedAt: null,
  
  setLoading: (loading, message = '') =>
    set({
      isLoading: loading,
      message,
      progress: loading ? 0 : 100,
      startedAt: loading ? Date.now() : null,
    }),
  
  setProgress: (progress) => set({ progress }),
}));

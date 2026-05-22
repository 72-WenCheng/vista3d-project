/**
 * 顶部工具栏组件
 */

import React from 'react';
import { useViewerStore, useLoadingStore } from '../../store/viewerStore';
import {
  Upload,
  Wand2,
  MousePointer,
  Move,
  ZoomIn,
  Contrast,
  Crosshair,
  Paintbrush,
  Eraser,
  Download,
  Eye,
  EyeOff,
  RotateCcw,
  Database,
} from 'lucide-react';
import type { ToolType } from '../../types';

interface ToolbarProps {
  onUploadClick: () => void;
  onExampleClick: () => void;
  onAutoSegment: () => void;
  onInteractiveSegment: () => void;
  onExport: () => void;
}

const tools: { id: ToolType; icon: React.ReactNode; label: string }[] = [
  { id: 'pan', icon: <Move className="w-4 h-4" />, label: '平移' },
  { id: 'zoom', icon: <ZoomIn className="w-4 h-4" />, label: '缩放' },
  { id: 'window', icon: <Contrast className="w-4 h-4" />, label: '窗宽窗位' },
  { id: 'crosshair', icon: <Crosshair className="w-4 h-4" />, label: '十字线' },
  { id: 'point', icon: <MousePointer className="w-4 h-4" />, label: '点击分割' },
  { id: 'brush', icon: <Paintbrush className="w-4 h-4" />, label: '画笔' },
  { id: 'eraser', icon: <Eraser className="w-4 h-4" />, label: '橡皮擦' },
];

export const Toolbar: React.FC<ToolbarProps> = ({
  onUploadClick,
  onExampleClick,
  onAutoSegment,
  onInteractiveSegment,
  onExport,
}) => {
  const INTERACTIVE_SEGMENT_ENABLED = false;
  const {
    currentVolume,
    currentMask,
    activeTool,
    setActiveTool,
    showMask,
    setShowMask,
    segmentationPoints,
    clearSegmentationPoints,
  } = useViewerStore();
  
  const { isLoading } = useLoadingStore();
  
  return (
    <div className="toolbar">
      {/* Logo */}
      <div className="flex items-center gap-2 pr-4 border-r border-border">
        <div className="w-8 h-8 bg-primary rounded-lg flex items-center justify-center">
          <span className="text-white font-bold text-sm">V3D</span>
        </div>
        <div>
          <h1 className="text-sm font-semibold">VISTA3D</h1>
          <p className="text-xs text-gray-500">医学影像分割</p>
        </div>
      </div>
      
      {/* 文件操作 */}
      <div className="toolbar-group">
        <button 
          className="btn btn-primary"
          onClick={onUploadClick}
          disabled={isLoading}
        >
          <Upload className="w-4 h-4" />
          上传
        </button>
        <button 
          className="btn btn-secondary"
          onClick={onExampleClick}
          disabled={isLoading}
          title="加载 NVIDIA 官方示例 CT 数据集"
        >
          <Database className="w-4 h-4" />
          示例数据
        </button>
      </div>
      
      {/* 分割操作 */}
      <div className="toolbar-group">
        <button
          className="btn btn-secondary"
          onClick={onAutoSegment}
          disabled={!currentVolume || isLoading}
          title="自动分割所有器官"
        >
          <Wand2 className="w-4 h-4" />
          自动分割
        </button>
        <button
          className="btn btn-secondary"
          onClick={onInteractiveSegment}
          disabled={!INTERACTIVE_SEGMENT_ENABLED || !currentVolume || segmentationPoints.length === 0 || isLoading}
          title={INTERACTIVE_SEGMENT_ENABLED ? '基于点击执行交互式分割' : '交互分割暂未开放'}
        >
          <MousePointer className="w-4 h-4" />
          交互分割
          {segmentationPoints.length > 0 && (
            <span className="ml-1 px-1.5 py-0.5 bg-primary rounded text-xs">
              {segmentationPoints.length}
            </span>
          )}
        </button>
        {segmentationPoints.length > 0 && (
          <button
            className="btn-icon"
            onClick={clearSegmentationPoints}
            title="清除标记点"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        )}
      </div>
      
      {/* 工具选择 */}
      <div className="toolbar-group">
        {tools.map((tool) => (
          <button
            key={tool.id}
            className={`btn-icon ${activeTool === tool.id ? 'active' : ''}`}
            onClick={() => {
              console.log('Tool clicked:', tool.id);
              setActiveTool(tool.id);
            }}
            title={tool.label}
            disabled={!currentVolume}
          >
            {tool.icon}
          </button>
        ))}
      </div>
      
      {/* 显示控制 */}
      <div className="toolbar-group">
        <button
          className={`btn-icon ${showMask ? 'active' : ''}`}
          onClick={() => setShowMask(!showMask)}
          disabled={!currentMask}
          title={showMask ? '隐藏分割' : '显示分割'}
        >
          {showMask ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
        </button>
      </div>
      
      {/* 导出 */}
      <div className="toolbar-group">
        <button
          className="btn btn-secondary"
          onClick={onExport}
          disabled={!currentMask || isLoading}
        >
          <Download className="w-4 h-4" />
          导出
        </button>
      </div>
      
      {/* 状态信息 */}
      <div className="flex-1" />
      <div className="text-xs text-gray-500">
        {currentVolume ? (
          <span>
            {currentVolume.filename} | 
            {currentVolume.dimensions.join(' × ')}
          </span>
        ) : (
          <span>未加载影像</span>
        )}
      </div>
    </div>
  );
};

export default Toolbar;

/**
 * 2D 切片查看器组件
 * 支持 Axial/Coronal/Sagittal 三视图
 * 实现工具：平移、缩放、窗宽窗位、十字线、点击分割
 */

import React, { useRef, useEffect, useState, useCallback, useMemo } from 'react';
import { useViewerStore } from '../../store/viewerStore';
import { getSlice } from '../../services/api';
import type { ViewPlane } from '../../types';

interface SliceViewerProps {
  plane: ViewPlane;
  className?: string;
}

const planeLabels = {
  axial: 'Axial (横断面)',
  coronal: 'Coronal (冠状面)',
  sagittal: 'Sagittal (矢状面)',
};

// 节流函数 - 限制函数调用频率
function throttle<T extends (...args: any[]) => void>(fn: T, delay: number): T {
  let lastCall = 0;
  let timeoutId: NodeJS.Timeout | null = null;
  
  return ((...args: Parameters<T>) => {
    const now = Date.now();
    const remaining = delay - (now - lastCall);
    
    if (remaining <= 0) {
      if (timeoutId) {
        clearTimeout(timeoutId);
        timeoutId = null;
      }
      lastCall = now;
      fn(...args);
    } else if (!timeoutId) {
      timeoutId = setTimeout(() => {
        lastCall = Date.now();
        timeoutId = null;
        fn(...args);
      }, remaining);
    }
  }) as T;
}

export const SliceViewer: React.FC<SliceViewerProps> = ({ plane, className }) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [imageData, setImageData] = useState<string | null>(null);
  const [maskData, setMaskData] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const isLoadingRef = useRef(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const pendingSliceRef = useRef<number | null>(null);
  
  // 工具交互状态
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 });
  const [zoomLevel, setZoomLevel] = useState(1);
  
  const {
    currentVolume,
    currentMask,
    sliceIndices,
    dimensions,
    setSliceIndex,
    windowPreset,
    windowSettings,
    setWindowSettings,
    setWindowPreset,
    showMask,
    maskOpacity,
    activeTool,
    addSegmentationPoint,
    removeSegmentationPoint,
    segmentationPoints,
    visibleOrgans,
    setCrosshairPosition,
    crosshairPosition,
  } = useViewerStore();
  
  const currentSlice = sliceIndices[plane];
  const totalSlices = dimensions[plane];
  
  // 加载切片（带取消和队列控制）
  const loadSlice = useCallback(async () => {
    if (!currentVolume) return;
    
    // 如果正在加载，记录待加载的切片
    if (isLoadingRef.current) {
      pendingSliceRef.current = currentSlice;
      return;
    }
    
    // 取消之前的请求
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();
    
    isLoadingRef.current = true;
    setIsLoading(true);
    
    try {
      // 将可见器官转换为数组
      const visibleLabelsArray = showMask && currentMask 
        ? Array.from(visibleOrgans)
        : undefined;
      
      const response = await getSlice(
        currentVolume.volume_id,
        plane,
        currentSlice,
        showMask && currentMask ? currentMask.mask_id : undefined,
        windowPreset || undefined,
        windowPreset ? undefined : windowSettings.center,
        windowPreset ? undefined : windowSettings.width,
        visibleLabelsArray
      );
      
      setImageData(`data:image/png;base64,${response.image_base64}`);
      if (response.mask_base64) {
        setMaskData(`data:image/png;base64,${response.mask_base64}`);
      } else {
        setMaskData(null);
      }
    } catch (error: any) {
      // 忽略取消的请求错误
      if (error?.name !== 'AbortError') {
        console.error('加载切片失败:', error);
      }
    } finally {
      isLoadingRef.current = false;
      setIsLoading(false);
      
      // 如果有待加载的切片，加载它
      if (pendingSliceRef.current !== null && pendingSliceRef.current !== currentSlice) {
        const pendingSlice = pendingSliceRef.current;
        pendingSliceRef.current = null;
        // 延迟一帧再加载，避免阻塞
        requestAnimationFrame(() => {
          setSliceIndex(plane, pendingSlice);
        });
      }
    }
  }, [currentVolume, currentMask, currentSlice, plane, windowPreset, windowSettings, showMask, visibleOrgans]);
  
  useEffect(() => {
    loadSlice();
  }, [loadSlice]);
  
  // 节流的切片更新函数 - 限制每 100ms 最多更新一次
  const throttledSetSliceIndex = useMemo(
    () => throttle((newIndex: number) => {
      setSliceIndex(plane, newIndex);
    }, 100),
    [plane, setSliceIndex]
  );
  
  // 节流的窗宽窗位更新函数
  const throttledSetWindowSettings = useMemo(
    () => throttle((center: number, width: number) => {
      setWindowPreset(null); // 清除预设
      setWindowSettings(center, width);
    }, 50),
    [setWindowSettings, setWindowPreset]
  );
  
  // 渲染到 Canvas
  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container || !imageData) return;
    
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    
    const img = new Image();
    img.onload = () => {
      // 设置 Canvas 大小
      const containerRect = container.getBoundingClientRect();
      canvas.width = containerRect.width;
      canvas.height = containerRect.height;
      
      // 计算基础缩放
      const baseScale = Math.min(
        containerRect.width / img.width,
        containerRect.height / img.height
      );
      
      // 清除背景
      ctx.fillStyle = '#000';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      
      // 应用缩放和平移
      const scale = baseScale * zoomLevel;
      const drawWidth = img.width * scale;
      const drawHeight = img.height * scale;
      const offsetX = (canvas.width - drawWidth) / 2 + panOffset.x;
      const offsetY = (canvas.height - drawHeight) / 2 + panOffset.y;
      
      ctx.drawImage(img, offsetX, offsetY, drawWidth, drawHeight);
      
      // 绘制分割蒙版
      if (maskData && showMask) {
        const maskImg = new Image();
        maskImg.onload = () => {
          ctx.globalAlpha = maskOpacity;
          ctx.drawImage(maskImg, offsetX, offsetY, drawWidth, drawHeight);
          ctx.globalAlpha = 1;
          
          // 绘制十字线
          drawCrosshair(ctx, containerRect.width, containerRect.height);
        };
        maskImg.src = maskData;
      } else {
        // 绘制十字线
        drawCrosshair(ctx, containerRect.width, containerRect.height);
      }
    };
    img.src = imageData;
  }, [imageData, maskData, showMask, maskOpacity, panOffset, zoomLevel, crosshairPosition, currentSlice, plane, dimensions]);
  
  // 绘制十字线
  const drawCrosshair = (ctx: CanvasRenderingContext2D, width: number, height: number) => {
    if (!crosshairPosition) return;
    
    let screenX = 0, screenY = 0;
    let shouldShow = false;
    
    if (plane === 'axial') {
      // 检查是否在当前切片附近
      if (Math.abs(crosshairPosition.z - currentSlice) < 1) {
        screenX = (crosshairPosition.x / dimensions.sagittal) * width;
        screenY = (crosshairPosition.y / dimensions.coronal) * height;
        shouldShow = true;
      }
    } else if (plane === 'coronal') {
      if (Math.abs(crosshairPosition.y - currentSlice) < 1) {
        screenX = (crosshairPosition.x / dimensions.sagittal) * width;
        screenY = (crosshairPosition.z / dimensions.axial) * height;
        shouldShow = true;
      }
    } else if (plane === 'sagittal') {
      if (Math.abs(crosshairPosition.x - currentSlice) < 1) {
        screenX = (crosshairPosition.y / dimensions.coronal) * width;
        screenY = (crosshairPosition.z / dimensions.axial) * height;
        shouldShow = true;
      }
    }
    
    if (shouldShow) {
      ctx.strokeStyle = '#ffff00';
      ctx.lineWidth = 1;
      
      // 垂直线
      ctx.beginPath();
      ctx.moveTo(screenX, 0);
      ctx.lineTo(screenX, height);
      ctx.stroke();
      
      // 水平线
      ctx.beginPath();
      ctx.moveTo(0, screenY);
      ctx.lineTo(width, screenY);
      ctx.stroke();
    }
  };
  
  // 获取光标样式
  const getCursor = () => {
    switch (activeTool) {
      case 'pan': return isDragging ? 'grabbing' : 'grab';
      case 'zoom': return 'zoom-in';
      case 'window': return 'ew-resize';
      case 'crosshair': return 'crosshair';
      case 'point': return 'crosshair';
      case 'brush': return 'cell';
      case 'eraser': return 'cell';
      default: return 'default';
    }
  };
  
  // 屏幕坐标转换为体数据坐标
  const screenToVolume = (screenX: number, screenY: number) => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    
    const rect = canvas.getBoundingClientRect();
    const clickX = screenX - rect.left;
    const clickY = screenY - rect.top;
    
    let x: number, y: number, z: number;
    
    if (plane === 'axial') {
      x = (clickX / rect.width) * dimensions.sagittal;
      y = (clickY / rect.height) * dimensions.coronal;
      z = currentSlice;
    } else if (plane === 'coronal') {
      x = (clickX / rect.width) * dimensions.sagittal;
      y = currentSlice;
      z = (clickY / rect.height) * dimensions.axial;
    } else {
      x = currentSlice;
      y = (clickX / rect.width) * dimensions.coronal;
      z = (clickY / rect.height) * dimensions.axial;
    }
    
    return { x, y, z };
  };
  
  // 处理滚轮滚动
  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    
    if (activeTool === 'zoom') {
      // 缩放模式：滚轮缩放
      const delta = e.deltaY > 0 ? 0.9 : 1.1;
      setZoomLevel(prev => Math.max(0.1, Math.min(10, prev * delta)));
    } else {
      // 其他模式：滚动切片
      const delta = e.deltaY > 0 ? 1 : -1;
      const newIndex = Math.max(0, Math.min(totalSlices - 1, currentSlice + delta));
      throttledSetSliceIndex(newIndex);
    }
  };
  
  // 处理滑块变化
  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    throttledSetSliceIndex(parseInt(e.target.value));
  };
  
  // 处理鼠标按下
  const handleMouseDown = (e: React.MouseEvent) => {
    if (!currentVolume) return;
    
    setIsDragging(true);
    setDragStart({ x: e.clientX, y: e.clientY });
    
    // 点击分割和十字线工具：立即响应单击
    if (activeTool === 'point') {
      const pos = screenToVolume(e.clientX, e.clientY);
      if (pos) {
        const point = { x: pos.x, y: pos.y, z: pos.z, label: 1 as 0 | 1 };
        console.log('Adding point:', point);
        addSegmentationPoint(point);
      }
    } else if (activeTool === 'crosshair') {
      const pos = screenToVolume(e.clientX, e.clientY);
      if (pos) {
        setCrosshairPosition(pos);
        // 同步更新三视图的切片位置
        setSliceIndex('axial', Math.round(pos.z));
        setSliceIndex('coronal', Math.round(pos.y));
        setSliceIndex('sagittal', Math.round(pos.x));
      }
    } else if (activeTool === 'eraser') {
      // 橡皮擦工具：删除最近的标记点
      const pos = screenToVolume(e.clientX, e.clientY);
      if (pos && segmentationPoints.length > 0) {
        // 找到距离点击位置最近的标记点
        let minDist = Infinity;
        let minIndex = -1;
        
        const canvas = canvasRef.current;
        const container = containerRef.current;
        if (canvas && container) {
          const containerRect = container.getBoundingClientRect();
          const clickX = e.clientX - containerRect.left;
          const clickY = e.clientY - containerRect.top;
          
          segmentationPoints.forEach((point, index) => {
            let screenX = 0, screenY = 0;
            let isVisible = false;
            
            // 计算点在当前视图中的屏幕位置
            if (plane === 'axial' && Math.abs(point.z - currentSlice) < 3) {
              screenX = (point.x / dimensions.sagittal) * containerRect.width;
              screenY = (point.y / dimensions.coronal) * containerRect.height;
              isVisible = true;
            } else if (plane === 'coronal' && Math.abs(point.y - currentSlice) < 3) {
              screenX = (point.x / dimensions.sagittal) * containerRect.width;
              screenY = (point.z / dimensions.axial) * containerRect.height;
              isVisible = true;
            } else if (plane === 'sagittal' && Math.abs(point.x - currentSlice) < 3) {
              screenX = (point.y / dimensions.coronal) * containerRect.width;
              screenY = (point.z / dimensions.axial) * containerRect.height;
              isVisible = true;
            }
            
            if (isVisible) {
              const dist = Math.sqrt(Math.pow(clickX - screenX, 2) + Math.pow(clickY - screenY, 2));
              if (dist < minDist) {
                minDist = dist;
                minIndex = index;
              }
            }
          });
          
          // 如果找到距离在 30 像素内的点，删除它
          if (minIndex >= 0 && minDist < 30) {
            console.log('Removing point at index:', minIndex);
            removeSegmentationPoint(minIndex);
          }
        }
      }
    }
  };
  
  // 处理鼠标移动
  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging || !currentVolume) return;
    
    const deltaX = e.clientX - dragStart.x;
    const deltaY = e.clientY - dragStart.y;
    
    switch (activeTool) {
      case 'pan':
        // 平移
        setPanOffset(prev => ({
          x: prev.x + deltaX,
          y: prev.y + deltaY
        }));
        setDragStart({ x: e.clientX, y: e.clientY });
        break;
        
      case 'zoom':
        // 垂直拖动缩放
        const zoomDelta = 1 + deltaY * -0.005;
        setZoomLevel(prev => Math.max(0.1, Math.min(10, prev * zoomDelta)));
        setDragStart({ x: e.clientX, y: e.clientY });
        break;
        
      case 'window':
        // 水平拖动调整窗宽，垂直拖动调整窗位
        const newCenter = windowSettings.center - deltaY * 2;
        const newWidth = Math.max(1, windowSettings.width + deltaX * 2);
        throttledSetWindowSettings(newCenter, newWidth);
        setDragStart({ x: e.clientX, y: e.clientY });
        break;
        
      case 'crosshair':
        // 十字线模式：拖动时持续更新
        const pos = screenToVolume(e.clientX, e.clientY);
        if (pos) {
          setCrosshairPosition(pos);
          setSliceIndex('axial', Math.round(pos.z));
          setSliceIndex('coronal', Math.round(pos.y));
          setSliceIndex('sagittal', Math.round(pos.x));
        }
        break;
    }
  };
  
  // 处理鼠标释放
  const handleMouseUp = () => {
    setIsDragging(false);
  };
  
  // 处理鼠标离开
  const handleMouseLeave = () => {
    setIsDragging(false);
  };
  
  // 双击重置所有设置
  const handleDoubleClick = () => {
    // 重置平移和缩放
    setPanOffset({ x: 0, y: 0 });
    setZoomLevel(1);
    // 重置窗宽窗位为默认腹部窗
    setWindowPreset('abdomen');
    // 清除十字线
    setCrosshairPosition(null);
  };
  
  return (
    <div 
      ref={containerRef}
      className={`viewer-container ${plane} relative ${className}`}
      onWheel={handleWheel}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseLeave}
      onDoubleClick={handleDoubleClick}
    >
      {/* 视图标签 - 不阻止点击 */}
      <div className={`viewer-label ${plane} pointer-events-none`}>
        {planeLabels[plane]}
      </div>
      
      {/* Canvas */}
      <canvas
        ref={canvasRef}
        className="w-full h-full"
        style={{ 
          cursor: getCursor(),
          opacity: isLoading ? 0.7 : 1,
          transition: 'opacity 0.1s'
        }}
      />
      
      {/* 显示点击的分割点 */}
      {segmentationPoints.map((point, index) => {
        // 根据当前平面和切片判断是否显示该点
        let shouldShow = false;
        let screenX = 0;
        let screenY = 0;
        
        const canvas = canvasRef.current;
        const container = containerRef.current;
        if (canvas && container) {
          const containerRect = container.getBoundingClientRect();
          
          if (plane === 'axial' && Math.abs(point.z - currentSlice) < 3) {
            shouldShow = true;
            screenX = (point.x / dimensions.sagittal) * containerRect.width;
            screenY = (point.y / dimensions.coronal) * containerRect.height;
          } else if (plane === 'coronal' && Math.abs(point.y - currentSlice) < 3) {
            shouldShow = true;
            screenX = (point.x / dimensions.sagittal) * containerRect.width;
            screenY = (point.z / dimensions.axial) * containerRect.height;
          } else if (plane === 'sagittal' && Math.abs(point.x - currentSlice) < 3) {
            shouldShow = true;
            screenX = (point.y / dimensions.coronal) * containerRect.width;
            screenY = (point.z / dimensions.axial) * containerRect.height;
          }
        }
        
        if (!shouldShow) return null;
        
        return (
          <div
            key={index}
            className="absolute pointer-events-none"
            style={{
              left: screenX - 8,
              top: screenY - 8,
              width: 16,
              height: 16,
            }}
          >
            {/* 十字标记 */}
            <div className="absolute left-1/2 top-0 w-0.5 h-full bg-red-500 -translate-x-1/2" />
            <div className="absolute top-1/2 left-0 h-0.5 w-full bg-red-500 -translate-y-1/2" />
            {/* 圆点 */}
            <div className={`absolute left-1/2 top-1/2 w-2 h-2 rounded-full -translate-x-1/2 -translate-y-1/2 ${
              point.label === 1 ? 'bg-green-500' : 'bg-red-500'
            }`} />
          </div>
        );
      })}
      
      {/* 加载指示器 */}
      {isLoading && (
        <div className="absolute top-2 right-2 pointer-events-none">
          <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
        </div>
      )}
      
      {/* 切片信息和缩放信息 */}
      <div className="absolute bottom-2 left-2 text-xs text-white/70 bg-black/50 px-2 py-1 rounded pointer-events-none">
        {currentSlice + 1} / {totalSlices}
        {zoomLevel !== 1 && ` | ${Math.round(zoomLevel * 100)}%`}
      </div>
      
      {/* 窗宽窗位信息 */}
      {activeTool === 'window' && (
        <div className="absolute top-2 left-2 text-xs text-white/70 bg-black/50 px-2 py-1 rounded pointer-events-none">
          WL: {Math.round(windowSettings.center)} / WW: {Math.round(windowSettings.width)}
        </div>
      )}
      
      {/* 垂直滑块 */}
      {totalSlices > 0 && (
        <div className="slice-slider">
          <input
            type="range"
            min={0}
            max={totalSlices - 1}
            value={currentSlice}
            onChange={handleSliderChange}
          />
        </div>
      )}
      
      {/* 无数据提示 - 不阻止点击 */}
      {!currentVolume && (
        <div className="absolute inset-0 flex items-center justify-center text-white/50 pointer-events-none">
          <span>请上传影像文件</span>
        </div>
      )}
      
      {/* 工具提示 */}
      {currentVolume && (
        <div className="absolute bottom-2 right-12 text-xs text-white/50 bg-black/30 px-2 py-1 rounded pointer-events-none">
          {activeTool === 'pan' && '拖动平移 | 双击重置全部'}
          {activeTool === 'zoom' && '拖动/滚轮缩放 | 双击重置全部'}
          {activeTool === 'window' && '↔窗宽 ↕窗位 | 双击重置全部'}
          {activeTool === 'crosshair' && '点击定位三视图 | 双击重置全部'}
          {activeTool === 'point' && '点击添加分割点 | 双击重置全部'}
          {activeTool === 'eraser' && '点击删除标记点 | 双击重置全部'}
          {activeTool === 'brush' && '双击重置全部'}
        </div>
      )}
    </div>
  );
};

export default SliceViewer;

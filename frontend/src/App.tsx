/**
 * VISTA3D 医学影像分割应用
 * 主组件
 */

import React, { useState, useCallback } from 'react';
import { useViewerStore, useLoadingStore } from './store/viewerStore';
import { 
  uploadVolume, 
  uploadDicomSeries,
  getVolumeDimensions, 
  autoSegment, 
  interactiveSegment,
  loadExample,
  getFriendlyErrorMessage
} from './services/api';

// 组件
import QuadViewLayout from './components/layout/QuadViewLayout';
import Toolbar from './components/tools/Toolbar';
import Sidebar from './components/tools/Sidebar';
import { UploadDialog } from './components/ui/UploadDialog';
import { ExportDialog } from './components/ui/ExportDialog';
import { SegmentDialog } from './components/ui/SegmentDialog';
import { ExampleDialog } from './components/ui/ExampleDialog';
import { LoadingOverlay } from './components/ui/LoadingOverlay';

import './index.css';

const App: React.FC = () => {
  const [showUploadDialog, setShowUploadDialog] = useState(false);
  const [showExportDialog, setShowExportDialog] = useState(false);
  const [showSegmentDialog, setShowSegmentDialog] = useState(false);
  const [showExampleDialog, setShowExampleDialog] = useState(false);
  
  const {
    setCurrentVolume,
    setCurrentMask,
    setDimensions,
    segmentationPoints,
    clearSegmentationPoints,
    setCrosshairPosition,
    currentVolume,
    currentMask,
  } = useViewerStore();
  
  const { setLoading } = useLoadingStore();

  const confirmReplaceCurrentResult = useCallback(() => {
    if (!currentMask) return true;
    const maskId = currentMask.mask_id;
    return window.confirm(
      `检测到你当前有未刷新的分割结果。\n\n` +
      `如需保留，请先导出或记录结果。\n` +
      `结果目录：backend/results/${maskId}\n\n` +
      `确定继续上传新文件并清空当前分割显示吗？`
    );
  }, [currentMask]);
  
  // 处理文件上传
  const handleUpload = useCallback(async (files: File[]) => {
    if (!confirmReplaceCurrentResult()) return;

    // 先清空旧分割相关显示，避免新上传期间仍显示旧结果
    setCurrentMask(null);
    clearSegmentationPoints();
    setCrosshairPosition(null);

    setLoading(true, '正在上传文件...');
    
    try {
      if (!files || files.length === 0) {
        throw new Error('未选择文件');
      }
      const isDicomSeries = files.length > 1 || files[0].name.toLowerCase().endsWith('.dcm');
      const volumeInfo = isDicomSeries
        ? await uploadDicomSeries(files)
        : await uploadVolume(files[0]);
      setCurrentVolume(volumeInfo);
      
      // 获取维度信息
      const dims = await getVolumeDimensions(volumeInfo.volume_id);
      setDimensions(dims);
      
      // 清除之前的分割结果
      setCurrentMask(null);
      
      setLoading(false);
    } catch (error: any) {
      setLoading(false);
      throw new Error(getFriendlyErrorMessage(error, '上传'));
    }
  }, [
    confirmReplaceCurrentResult,
    setCurrentMask,
    clearSegmentationPoints,
    setCrosshairPosition,
    setLoading,
    setCurrentVolume,
    setDimensions,
  ]);
  
  // 加载示例数据集
  const handleLoadExample = useCallback(async (exampleId: string) => {
    if (!confirmReplaceCurrentResult()) return;

    // 先清空旧分割相关显示，避免新示例加载期间仍显示旧结果
    setCurrentMask(null);
    clearSegmentationPoints();
    setCrosshairPosition(null);

    console.log('[App] handleLoadExample 开始:', exampleId);
    setLoading(true, '正在下载示例数据集...\n这可能需要几秒钟');
    
    try {
      console.log('[App] 调用 API loadExample...');
      const volumeInfo = await loadExample(exampleId);
      console.log('[App] API 返回 volumeInfo:', volumeInfo);
      setCurrentVolume(volumeInfo);
      
      // 获取维度信息
      console.log('[App] 获取维度信息...');
      const dims = await getVolumeDimensions(volumeInfo.volume_id);
      console.log('[App] 维度信息:', dims);
      setDimensions(dims);
      
      // 清除之前的分割结果
      setCurrentMask(null);
      
      console.log('[App] 加载完成');
      setLoading(false);
    } catch (error: any) {
      console.error('[App] 加载出错:', error);
      console.error('[App] 错误详情:', error.response?.data);
      setLoading(false);
      throw new Error(getFriendlyErrorMessage(error, '示例加载'));
    }
  }, [
    confirmReplaceCurrentResult,
    setCurrentMask,
    clearSegmentationPoints,
    setCrosshairPosition,
    setCurrentVolume,
    setDimensions,
    setLoading,
  ]);
  
  // 自动分割
  const handleAutoSegment = useCallback(async (classLabels?: number[]) => {
    if (!currentVolume) return;
    
    const labelInfo = classLabels ? `${classLabels.length} 个结构` : '所有结构';
    setLoading(true, `正在执行自动分割...\n分割目标: ${labelInfo}\n这可能需要 1-2 分钟`);
    
    try {
      const result = await autoSegment(currentVolume.volume_id, classLabels);
      setCurrentMask(result);
      setLoading(false);
      
      // 显示缺失器官的提示
      if (result.classes_missing && result.classes_missing.length > 0) {
        const missingNames = result.classes_missing.map(c => c.name_cn || c.name).join('、');
        const foundNames = result.classes_found.map(c => c.name_cn || c.name).join('、');
        setTimeout(() => {
          alert(`分割完成！\n\n✅ 找到: ${foundNames || '无'}\n❌ 未找到: ${missingNames}\n\n提示: 部分器官可能不在当前 CT 扫描范围内`);
        }, 100);
      }
    } catch (error: any) {
      setLoading(false);
      console.error('自动分割失败:', error);
      alert(getFriendlyErrorMessage(error, '自动分割'));
    }
  }, [currentVolume, setCurrentMask, setLoading]);
  
  // 交互式分割
  const handleInteractiveSegment = useCallback(async () => {
    if (!currentVolume || segmentationPoints.length === 0) return;
    
    setLoading(true, '正在执行交互式分割...');
    
    try {
      const points = segmentationPoints.map(p => ({ x: p.x, y: p.y, z: p.z }));
      const labels = segmentationPoints.map(p => p.label);
      
      const result = await interactiveSegment(
        currentVolume.volume_id,
        points,
        labels,
        currentMask?.mask_id
      );
      
      setCurrentMask(result);
      clearSegmentationPoints();
      setLoading(false);
    } catch (error: any) {
      setLoading(false);
      console.error('交互式分割失败:', error);
      alert(getFriendlyErrorMessage(error, '交互分割'));
    }
  }, [currentVolume, currentMask, segmentationPoints, setCurrentMask, clearSegmentationPoints, setLoading]);
  
  return (
    <div className="h-screen flex flex-col bg-background">
      {/* 顶部工具栏 */}
      <Toolbar
        onUploadClick={() => setShowUploadDialog(true)}
        onExampleClick={() => setShowExampleDialog(true)}
        onAutoSegment={() => setShowSegmentDialog(true)}
        onInteractiveSegment={handleInteractiveSegment}
        onExport={() => setShowExportDialog(true)}
      />
      
      {/* 主内容区 */}
      <div className="flex-1 flex min-h-0">
        {/* 四视图区域 */}
        <div className="flex-1 min-w-0">
          <QuadViewLayout />
        </div>
        
        {/* 右侧边栏 */}
        <Sidebar />
      </div>
      
      {/* 对话框 */}
      <UploadDialog
        isOpen={showUploadDialog}
        onClose={() => setShowUploadDialog(false)}
        onUpload={handleUpload}
      />
      
      <ExampleDialog
        isOpen={showExampleDialog}
        onClose={() => setShowExampleDialog(false)}
        onLoadExample={handleLoadExample}
      />
      
      <ExportDialog
        isOpen={showExportDialog}
        onClose={() => setShowExportDialog(false)}
      />
      
      <SegmentDialog
        isOpen={showSegmentDialog}
        onClose={() => setShowSegmentDialog(false)}
        onSegment={handleAutoSegment}
      />
      
      {/* 加载遮罩 */}
      <LoadingOverlay />
    </div>
  );
};

export default App;

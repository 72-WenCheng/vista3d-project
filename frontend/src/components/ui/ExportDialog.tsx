/**
 * 导出对话框组件
 */

import React, { useState } from 'react';
import { Download, X, FileBox, FileType2, Box } from 'lucide-react';
import { useViewerStore } from '../../store/viewerStore';
import { getFriendlyErrorMessage } from '../../services/api';

interface ExportDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

type ExportFormat = 'nifti' | 'nrrd' | 'stl';

const formatInfo: Record<ExportFormat, { icon: React.ReactNode; name: string; desc: string }> = {
  nifti: {
    icon: <FileType2 className="w-8 h-8" />,
    name: 'NIfTI (.nii.gz)',
    desc: '标准医学影像格式，适用于进一步分析',
  },
  nrrd: {
    icon: <FileBox className="w-8 h-8" />,
    name: 'NRRD (.nrrd)',
    desc: '原始分割结果格式',
  },
  stl: {
    icon: <Box className="w-8 h-8" />,
    name: 'STL (.stl)',
    desc: '3D 网格格式，适用于 3D 打印和可视化',
  },
};

export const ExportDialog: React.FC<ExportDialogProps> = ({ isOpen, onClose }) => {
  const { currentMask, visibleOrgans } = useViewerStore();
  const [selectedFormat, setSelectedFormat] = useState<ExportFormat>('nifti');
  const [exportVisible, setExportVisible] = useState(true);
  const [isExporting, setIsExporting] = useState(false);

  const parseFilenameFromDisposition = (disposition: string | null): string | null => {
    if (!disposition) return null;
    // 优先匹配 RFC5987 filename*=UTF-8''...
    const utf8 = disposition.match(/filename\*\s*=\s*UTF-8''([^;]+)/i);
    if (utf8?.[1]) {
      try {
        return decodeURIComponent(utf8[1].replace(/["']/g, ''));
      } catch {
        return utf8[1].replace(/["']/g, '');
      }
    }
    const normal = disposition.match(/filename\s*=\s*("?)([^";]+)\1/i);
    return normal?.[2] || null;
  };
  
  const handleExport = async () => {
    if (!currentMask) return;
    
    setIsExporting(true);
    
    try {
      const classLabels = exportVisible 
        ? Array.from(visibleOrgans) 
        : undefined;

      // 直接拼下载链接，避免新开窗口
      // 由后端 Content-Disposition 决定文件名
      const params = new URLSearchParams({ format: selectedFormat });
      if (selectedFormat !== 'nrrd' && classLabels && classLabels.length > 0) {
        params.set('labels', classLabels.join(','));
      }
      const downloadLink = `/api/v1/export/${currentMask.mask_id}/download?${params.toString()}`;
      const response = await fetch(downloadLink, { method: 'GET' });
      if (!response.ok) {
        throw new Error(`导出失败: HTTP ${response.status}`);
      }

      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const disposition = response.headers.get('content-disposition');
      const fallbackName = `segmentation.${selectedFormat === 'nifti' ? 'nii.gz' : selectedFormat}`;
      const filename = parseFilenameFromDisposition(disposition) || fallbackName;

      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(objectUrl);
      
    } catch (error: any) {
      console.error('导出失败:', error);
      alert(getFriendlyErrorMessage(error, '导出'));
    } finally {
      setIsExporting(false);
    }
  };
  
  if (!isOpen) return null;
  
  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-surface rounded-xl shadow-2xl w-full max-w-md p-6">
        {/* 标题 */}
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold">导出分割结果</h2>
          <button className="btn-icon" onClick={onClose}>
            <X className="w-5 h-5" />
          </button>
        </div>
        
        {/* 格式选择 */}
        <div className="space-y-3 mb-6">
          <label className="text-sm text-gray-400">选择导出格式</label>
          <div className="grid grid-cols-3 gap-3">
            {(Object.keys(formatInfo) as ExportFormat[]).map((format) => (
              <button
                key={format}
                className={`p-4 rounded-lg border-2 transition-all ${
                  selectedFormat === format
                    ? 'border-primary bg-primary/10'
                    : 'border-border hover:border-gray-500'
                }`}
                onClick={() => setSelectedFormat(format)}
              >
                <div className="flex flex-col items-center gap-2">
                  <div className={selectedFormat === format ? 'text-primary' : 'text-gray-500'}>
                    {formatInfo[format].icon}
                  </div>
                  <span className="text-xs font-medium">
                    {format.toUpperCase()}
                  </span>
                </div>
              </button>
            ))}
          </div>
          <p className="text-xs text-gray-500">{formatInfo[selectedFormat].desc}</p>
        </div>
        
        {/* 导出选项 */}
        <div className="mb-6">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={exportVisible}
              onChange={(e) => setExportVisible(e.target.checked)}
              className="w-4 h-4 rounded border-border bg-background"
            />
            <span className="text-sm">只导出当前可见的器官</span>
          </label>
          {exportVisible && visibleOrgans.size > 0 && (
            <p className="text-xs text-gray-500 mt-1 ml-6">
              将导出 {visibleOrgans.size} 个器官的分割结果
            </p>
          )}
        </div>
        
        {/* 按钮 */}
        <div className="flex gap-3">
          <button
            className="btn btn-secondary flex-1"
            onClick={onClose}
            disabled={isExporting}
          >
            取消
          </button>
          <button
            className="btn btn-primary flex-1"
            onClick={handleExport}
            disabled={isExporting || !currentMask}
          >
            {isExporting ? (
              <>
                <div className="spinner w-4 h-4" />
                导出中...
              </>
            ) : (
              <>
                <Download className="w-4 h-4" />
                导出
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ExportDialog;

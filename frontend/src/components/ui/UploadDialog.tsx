import React, { useEffect, useState, useRef } from 'react';
import { X, Upload, FileText, AlertCircle } from 'lucide-react';

interface UploadDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onUpload: (files: File[]) => Promise<void>;
}

export const UploadDialog: React.FC<UploadDialogProps> = ({
  isOpen,
  onClose,
  onUpload,
}) => {
  const [dragOver, setDragOver] = useState(false);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const resetDialogState = () => {
    setError(null);
    setSelectedFiles([]);
    setDragOver(false);
    setUploading(false);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleCloseDialog = () => {
    resetDialogState();
    onClose();
  };

  useEffect(() => {
    if (isOpen) {
      // 每次重新打开弹窗，清理上一次的错误提示和残留选择
      resetDialogState();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = () => {
    setDragOver(false);
  };

  const collectDroppedFiles = async (items: DataTransferItemList): Promise<File[]> => {
    const out: File[] = [];

    const walkEntry = (entry: any): Promise<void> =>
      new Promise((resolve) => {
        if (!entry) {
          resolve();
          return;
        }
        if (entry.isFile) {
          entry.file(
            (file: File) => {
              out.push(file);
              resolve();
            },
            () => resolve()
          );
          return;
        }
        if (entry.isDirectory) {
          const reader = entry.createReader();
          const readAll = () => {
            reader.readEntries(async (entries: any[]) => {
              if (!entries || entries.length === 0) {
                resolve();
                return;
              }
              for (const child of entries) {
                // eslint-disable-next-line no-await-in-loop
                await walkEntry(child);
              }
              readAll();
            }, () => resolve());
          };
          readAll();
          return;
        }
        resolve();
      });

    const tasks: Promise<void>[] = [];
    for (const item of Array.from(items)) {
      const entry = (item as any).webkitGetAsEntry?.();
      if (entry) {
        tasks.push(walkEntry(entry));
      } else if (item.kind === 'file') {
        const f = item.getAsFile();
        if (f) out.push(f);
      }
    }
    await Promise.all(tasks);
    return out;
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const files = await collectDroppedFiles(e.dataTransfer.items);
    if (files.length > 0) {
      validateAndSetFiles(files);
    } else {
      setError('未识别到可上传文件，请重试或点击“选择 DICOM 多文件”');
    }
  };

  const validateAndSetFiles = (files: File[]) => {
    if (!files.length) return;
    const validExtensions = ['.nii', '.nii.gz', '.nrrd', '.dcm'];
    const isLikelyDicom = (name: string) => {
      const low = name.toLowerCase();
      if (low.endsWith('.dcm')) return true;
      // 医院常见无扩展名 DICOM（如 "203" / "IM0001"）
      return !name.includes('.');
    };
    const invalid = files.find((f) => {
      const low = f.name.toLowerCase();
      if (validExtensions.some(ext => low.endsWith(ext))) return false;
      // 多文件场景允许无扩展名 DICOM
      if (files.length > 1 && isLikelyDicom(f.name)) return false;
      return true;
    });
    if (invalid) {
      setError(`不支持的文件格式: ${invalid.name}`);
      setSelectedFiles([]);
      return;
    }

    // 多文件仅允许 DICOM 序列
    if (files.length > 1) {
      const nonDicom = files.find((f) => {
        const low = f.name.toLowerCase();
        return !(low.endsWith('.dcm') || !f.name.includes('.'));
      });
      if (nonDicom) {
        setError('多文件/文件夹上传仅支持 DICOM(.dcm) 序列');
        setSelectedFiles([]);
        return;
      }
    }
    
    setError(null);
    setSelectedFiles(files);
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      validateAndSetFiles(Array.from(files));
    }
  };

  const handleUpload = async () => {
    if (!selectedFiles.length) return;
    
    setUploading(true);
    setError(null);
    
    try {
      await onUpload(selectedFiles);
      onClose();
      setSelectedFiles([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : '上传失败');
    } finally {
      setUploading(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-gray-800 rounded-lg shadow-xl w-full max-w-md mx-4">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-700">
          <h2 className="text-lg font-semibold text-white">上传医学影像</h2>
          <button
            onClick={handleCloseDialog}
            className="p-1 hover:bg-gray-700 rounded transition-colors"
          >
            <X className="w-5 h-5 text-gray-400" />
          </button>
        </div>

        {/* Content */}
        <div className="p-4">
          {/* 文件上传区域 */}
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
              dragOver
                ? 'border-blue-500 bg-blue-500/10'
                : 'border-gray-600 hover:border-gray-500'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".nii,.nii.gz,.nrrd,.dcm"
              multiple
              onChange={handleFileSelect}
              className="hidden"
            />
            <Upload className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-300 mb-2">
              拖拽文件到此处，或点击选择（推荐多文件 DICOM）
            </p>
            <p className="text-gray-500 text-sm">
              支持 NIfTI（.nii, .nii.gz）/ NRRD（.nrrd）单文件；DICOM 支持单文件与多文件序列
            </p>
          </div>

          {/* 推荐主流程：多文件 DICOM 选择（最稳定，跨浏览器） */}
          <div className="mt-3 flex flex-col items-center gap-2">
            <button
              type="button"
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                if (fileInputRef.current) {
                  fileInputRef.current.value = '';
                  fileInputRef.current.click();
                }
              }}
              className="text-sm text-blue-400 hover:text-blue-300 underline"
            >
              选择 DICOM 多文件（推荐）
            </button>
            <p className="text-xs text-gray-400 text-center leading-5">
              操作提示：进入病例文件夹后按 <span className="font-semibold text-gray-300">Ctrl + A</span> 全选，
              再点“打开”即可上传整个序列
            </p>
          </div>

          {/* 选中的文件 */}
          {selectedFiles.length > 0 && (
            <div className="mt-4 p-3 bg-gray-700 rounded-lg flex items-center gap-3">
              <FileText className="w-8 h-8 text-blue-400" />
              <div className="flex-1 min-w-0">
                <p className="text-white truncate">
                  {selectedFiles.length === 1 ? selectedFiles[0].name : `已选择 ${selectedFiles.length} 个文件`}
                </p>
                <p className="text-gray-400 text-sm">
                  {formatFileSize(selectedFiles.reduce((s, f) => s + f.size, 0))}
                </p>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedFiles([]);
                }}
                className="p-1 hover:bg-gray-600 rounded"
              >
                <X className="w-4 h-4 text-gray-400" />
              </button>
            </div>
          )}

          {/* 错误提示 */}
          {error && (
            <div className="mt-4 p-3 bg-red-500/20 border border-red-500/50 rounded-lg flex items-start gap-2">
              <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
              <p className="text-red-400 text-sm">{error}</p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex justify-end gap-3 p-4 border-t border-gray-700">
          <button
            onClick={handleCloseDialog}
            className="px-4 py-2 text-gray-300 hover:bg-gray-700 rounded transition-colors"
          >
            取消
          </button>
          <button
            onClick={handleUpload}
            disabled={!selectedFiles.length || uploading}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center gap-2"
          >
            {uploading ? (
              <>
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                上传中...
              </>
            ) : (
              <>
                <Upload className="w-4 h-4" />
                上传
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

/**
 * 示例数据集选择对话框
 */

import React, { useState } from 'react';
import { X, Database, ChevronRight } from 'lucide-react';

interface ExampleDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onLoadExample: (exampleId: string) => Promise<void>;
}

// NVIDIA 官方示例数据集
const exampleDatasets = [
  {
    id: 'abdomen',
    name: 'Abdomen CT',
    name_cn: '腹部 CT',
    description: '包含肝脏、脾脏、肾脏、胰腺等器官',
  },
  {
    id: 'chest',
    name: 'Chest CT',
    name_cn: '胸部 CT',
    description: '包含肺部、心脏、气管等结构',
  },
  {
    id: 'upper_body',
    name: 'Upper Body CT',
    name_cn: '上身 CT',
    description: '胸腹部完整扫描',
  },
  {
    id: 'bone_lesion',
    name: 'Bone Lesion CT',
    name_cn: '骨病变 CT',
    description: '包含骨骼病变区域',
  },
  {
    id: 'colon_tumor',
    name: 'Colon Tumor CT',
    name_cn: '结肠肿瘤 CT',
    description: '包含结肠肿瘤病灶',
  },
  {
    id: 'hepatic_tumor',
    name: 'Hepatic Tumor CT',
    name_cn: '肝肿瘤 CT',
    description: '包含肝脏肿瘤病灶',
  },
  {
    id: 'pancreas_tumor',
    name: 'Pancreas Tumor CT',
    name_cn: '胰腺肿瘤 CT',
    description: '包含胰腺肿瘤病灶',
  },
];

// 当前仅开放可稳定下载的示例
const ENABLED_EXAMPLES = new Set(['abdomen', 'chest', 'upper_body']);

export const ExampleDialog: React.FC<ExampleDialogProps> = ({
  isOpen,
  onClose,
  onLoadExample,
}) => {
  const [loadingExample, setLoadingExample] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  
  if (!isOpen) return null;
  
  const handleLoadExample = async (exampleId: string) => {
    if (!ENABLED_EXAMPLES.has(exampleId)) return;
    console.log('[ExampleDialog] 开始加载示例:', exampleId);
    setLoadingExample(exampleId);
    setError(null);
    
    try {
      console.log('[ExampleDialog] 调用 onLoadExample...');
      await onLoadExample(exampleId);
      console.log('[ExampleDialog] 加载成功，关闭对话框');
      onClose();
    } catch (err: any) {
      console.error('[ExampleDialog] 加载失败:', err);
      setError(
        '示例数据暂时不可用，请稍后重试或改用本地上传。\n' +
        '（下载源繁忙或网络波动）'
      );
    } finally {
      setLoadingExample(null);
    }
  };
  
  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-surface rounded-xl shadow-2xl w-full max-w-md p-6">
        {/* 标题 */}
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Database className="w-5 h-5 text-primary" />
            <h2 className="text-lg font-semibold">示例数据集</h2>
          </div>
          <button 
            className="btn-icon"
            onClick={onClose}
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        
        <p className="text-sm text-gray-500 mb-4">
          选择 NVIDIA 官方 CT 数据集进行测试
        </p>
        
        {/* 示例数据集列表 */}
        <div className="space-y-2 max-h-80 overflow-y-auto">
          {exampleDatasets.map((dataset) => (
            (() => {
              const enabled = ENABLED_EXAMPLES.has(dataset.id);
              return (
            <button
              key={dataset.id}
              className={`w-full text-left p-3 rounded-lg border transition-colors ${
                enabled
                  ? 'border-border hover:border-primary hover:bg-primary/5'
                  : 'border-border/60 bg-gray-800/40 opacity-50 cursor-not-allowed'
              }`}
              onClick={() => handleLoadExample(dataset.id)}
              disabled={loadingExample !== null || !enabled}
            >
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  <div className="font-medium flex items-center gap-2">
                    {dataset.name_cn}
                    <span className="text-xs text-gray-500">({dataset.name})</span>
                    {!enabled && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-700 text-gray-300">
                        暂不可用
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-gray-500 mt-0.5">
                    {dataset.description}
                  </div>
                </div>
                {loadingExample === dataset.id ? (
                  <div className="spinner w-5 h-5" />
                ) : (
                  <ChevronRight className="w-5 h-5 text-gray-500" />
                )}
              </div>
            </button>
              );
            })()
          ))}
        </div>
        
        {/* 错误提示 */}
        {error && (
          <div className="mt-4 p-3 bg-red-500/10 border border-red-500/30 rounded-lg">
            <p className="text-sm text-red-400">{error}</p>
          </div>
        )}
        
        {/* 说明 */}
        <p className="text-xs text-gray-600 mt-4 text-center">
          数据来源: NVIDIA NGC · 仅供教学研究用途
        </p>
      </div>
    </div>
  );
};

export default ExampleDialog;

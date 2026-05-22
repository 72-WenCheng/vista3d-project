/**
 * 分割选项对话框
 */

import React, { useState } from 'react';
import { X, Wand2, Check, CheckSquare, Square } from 'lucide-react';

interface SegmentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSegment: (classLabels: number[] | undefined) => void;
}

// 常用器官预设
const organPresets = [
  {
    name: '全部器官',
    description: '分割所有 117+ 种解剖结构（较慢）',
    labels: undefined, // undefined = 全部
  },
  {
    name: '主要器官',
    description: '肝脏、脾脏、肾脏、胰腺、胆囊、胃',
    labels: [1, 2, 3, 4, 5, 6, 7],
  },
  {
    name: '肺部结构',
    description: '肺叶、气管、食管',
    labels: [10, 11, 12, 13, 14, 15, 16],
  },
  {
    name: '心血管',
    description: '心脏、主动脉、肺动脉、腔静脉',
    labels: [51, 52, 53, 62],
  },
  {
    name: '脊柱',
    description: '椎骨 C1-L5 和骶骨',
    labels: [25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50],
  },
];

// 单个器官选择
const individualOrgans = [
  { label: 1, name: '脾脏', category: 'organ' },
  { label: 2, name: '右肾', category: 'organ' },
  { label: 3, name: '左肾', category: 'organ' },
  { label: 4, name: '胆囊', category: 'organ' },
  { label: 5, name: '肝脏', category: 'organ' },
  { label: 6, name: '胃', category: 'organ' },
  { label: 7, name: '胰腺', category: 'organ' },
  { label: 10, name: '左肺上叶', category: 'lung' },
  { label: 11, name: '左肺下叶', category: 'lung' },
  { label: 12, name: '右肺上叶', category: 'lung' },
  { label: 13, name: '右肺中叶', category: 'lung' },
  { label: 14, name: '右肺下叶', category: 'lung' },
  { label: 51, name: '心脏', category: 'organ' },
  { label: 52, name: '主动脉', category: 'vessel' },
  { label: 15, name: '食管', category: 'organ' },
  { label: 16, name: '气管', category: 'organ' },
];

export const SegmentDialog: React.FC<SegmentDialogProps> = ({
  isOpen,
  onClose,
  onSegment,
}) => {
  const [mode, setMode] = useState<'preset' | 'custom'>('preset');
  const [selectedPreset, setSelectedPreset] = useState(0);
  const [selectedLabels, setSelectedLabels] = useState<Set<number>>(new Set());
  
  if (!isOpen) return null;
  
  const toggleLabel = (label: number) => {
    const newSet = new Set(selectedLabels);
    if (newSet.has(label)) {
      newSet.delete(label);
    } else {
      newSet.add(label);
    }
    setSelectedLabels(newSet);
  };
  
  const handleSegment = () => {
    if (mode === 'preset') {
      onSegment(organPresets[selectedPreset].labels);
    } else {
      if (selectedLabels.size === 0) {
        onSegment(undefined); // 全部
      } else {
        onSegment(Array.from(selectedLabels));
      }
    }
    onClose();
  };
  
  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-surface rounded-lg shadow-xl w-full max-w-lg mx-4">
        {/* 头部 */}
        <div className="flex items-center justify-between p-4 border-b border-border">
          <div className="flex items-center gap-2">
            <Wand2 className="w-5 h-5 text-primary" />
            <h2 className="text-lg font-semibold">自动分割设置</h2>
          </div>
          <button 
            className="btn-icon"
            onClick={onClose}
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        
        {/* 模式选择 */}
        <div className="p-4 border-b border-border">
          <div className="flex gap-2">
            <button
              className={`flex-1 py-2 px-4 rounded-lg text-sm font-medium transition-colors ${
                mode === 'preset' 
                  ? 'bg-primary text-white' 
                  : 'bg-background text-foreground hover:bg-gray-700'
              }`}
              onClick={() => setMode('preset')}
            >
              预设模式
            </button>
            <button
              className={`flex-1 py-2 px-4 rounded-lg text-sm font-medium transition-colors ${
                mode === 'custom' 
                  ? 'bg-primary text-white' 
                  : 'bg-background text-foreground hover:bg-gray-700'
              }`}
              onClick={() => setMode('custom')}
            >
              自定义选择
            </button>
          </div>
        </div>
        
        {/* 内容区域 */}
        <div className="p-4 max-h-80 overflow-y-auto">
          {mode === 'preset' ? (
            <div className="space-y-2">
              {organPresets.map((preset, index) => (
                <button
                  key={index}
                  className={`w-full text-left p-3 rounded-lg border transition-colors ${
                    selectedPreset === index
                      ? 'border-primary bg-primary/10'
                      : 'border-border hover:border-gray-500'
                  }`}
                  onClick={() => setSelectedPreset(index)}
                >
                  <div className="flex items-center gap-2">
                    {selectedPreset === index ? (
                      <Check className="w-5 h-5 text-primary" />
                    ) : (
                      <div className="w-5 h-5 rounded-full border-2 border-gray-500" />
                    )}
                    <div>
                      <div className="font-medium">{preset.name}</div>
                      <div className="text-xs text-gray-500">{preset.description}</div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-2">
              {individualOrgans.map((organ) => (
                <button
                  key={organ.label}
                  className={`flex items-center gap-2 p-2 rounded-lg border text-sm transition-colors ${
                    selectedLabels.has(organ.label)
                      ? 'border-primary bg-primary/10'
                      : 'border-border hover:border-gray-500'
                  }`}
                  onClick={() => toggleLabel(organ.label)}
                >
                  {selectedLabels.has(organ.label) ? (
                    <CheckSquare className="w-4 h-4 text-primary" />
                  ) : (
                    <Square className="w-4 h-4 text-gray-500" />
                  )}
                  <span>{organ.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
        
        {/* 底部 */}
        <div className="p-4 border-t border-border flex justify-between items-center">
          <div className="text-xs text-gray-500">
            {mode === 'preset' 
              ? `将分割: ${organPresets[selectedPreset].labels?.length || '全部'} 个结构`
              : `已选择: ${selectedLabels.size || '全部'} 个结构`
            }
          </div>
          <div className="flex gap-2">
            <button
              className="btn btn-secondary"
              onClick={onClose}
            >
              取消
            </button>
            <button
              className="btn btn-primary"
              onClick={handleSegment}
            >
              <Wand2 className="w-4 h-4" />
              开始分割
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default SegmentDialog;

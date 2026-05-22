/**
 * 侧边栏组件 - 器官列表和设置
 */

import React from 'react';
import { useViewerStore } from '../../store/viewerStore';
import { 
  Eye, 
  EyeOff, 
  Layers
} from 'lucide-react';

// 器官颜色
const organColors: Record<string, string> = {
  organ: '#22c55e',
  lung: '#3b82f6',
  bone: '#eab308',
  vessel: '#ef4444',
  lesion: '#a855f7',
};

export const Sidebar: React.FC = () => {
  const {
    organList,
    visibleOrgans,
    toggleOrganVisibility,
    setAllOrgansVisible,
    showMask,
    setShowMask,
    maskOpacity,
    setMaskOpacity,
    windowPreset,
    setWindowPreset,
  } = useViewerStore();
  
  // 按类别分组器官
  const groupedOrgans = organList.reduce((acc, organ) => {
    const category = organ.category || 'other';
    if (!acc[category]) acc[category] = [];
    acc[category].push(organ);
    return acc;
  }, {} as Record<string, typeof organList>);
  
  const categoryLabels: Record<string, string> = {
    organ: '器官',
    lung: '肺部',
    bone: '骨骼',
    vessel: '血管',
    lesion: '病灶',
    other: '其他',
  };
  
  return (
    <div className="sidebar flex flex-col h-full">
      {/* 显示设置 */}
      <div className="sidebar-section">
        <h3 className="sidebar-title">显示设置</h3>
        
        {/* 分割显示开关 */}
        <div className="flex items-center justify-between mb-3">
          <span className="text-sm">显示分割</span>
          <button
            className={`w-12 h-6 rounded-full transition-colors ${
              showMask ? 'bg-primary' : 'bg-gray-600'
            }`}
            onClick={() => setShowMask(!showMask)}
          >
            <div
              className={`w-5 h-5 rounded-full bg-white transition-transform ${
                showMask ? 'translate-x-6' : 'translate-x-0.5'
              }`}
            />
          </button>
        </div>
        
        {/* 透明度 */}
        <div className="mb-3">
          <div className="flex items-center justify-between mb-1">
            <span className="text-sm">透明度</span>
            <span className="text-xs text-gray-400">{Math.round(maskOpacity * 100)}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={100}
            value={maskOpacity * 100}
            onChange={(e) => setMaskOpacity(parseInt(e.target.value) / 100)}
            className="w-full h-1 bg-gray-600 rounded-lg appearance-none cursor-pointer"
          />
        </div>
        
        {/* 窗宽窗位预设 */}
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-sm">窗宽窗位</span>
          </div>
          <select
            value={windowPreset || ''}
            onChange={(e) => setWindowPreset(e.target.value || null)}
            className="w-full bg-background border border-border rounded px-2 py-1 text-sm"
          >
            <option value="">自定义</option>
            <option value="lung">肺窗</option>
            <option value="mediastinum">纵隔窗</option>
            <option value="bone">骨窗</option>
            <option value="brain">脑窗</option>
            <option value="liver">肝窗</option>
            <option value="abdomen">腹部窗</option>
          </select>
        </div>
      </div>
      
      {/* 器官列表 */}
      <div className="sidebar-section flex-1 overflow-y-auto">
        <div className="flex items-center justify-between mb-2">
          <h3 className="sidebar-title mb-0">
            <Layers className="inline w-4 h-4 mr-1" />
            分割结果
          </h3>
          {organList.length > 0 && (
            <div className="flex gap-1">
              <button
                className="text-xs text-primary hover:underline"
                onClick={() => setAllOrgansVisible(true)}
              >
                全选
              </button>
              <span className="text-gray-500">|</span>
              <button
                className="text-xs text-primary hover:underline"
                onClick={() => setAllOrgansVisible(false)}
              >
                全不选
              </button>
            </div>
          )}
        </div>
        
        {organList.length === 0 ? (
          <div className="text-sm text-gray-500 text-center py-8">
            暂无分割结果
            <br />
            <span className="text-xs">请先执行自动分割</span>
          </div>
        ) : (
          <div className="space-y-2">
            {Object.entries(groupedOrgans).map(([category, organs]) => (
              <div key={category}>
                <div className="text-xs text-gray-500 uppercase mb-1 flex items-center gap-1">
                  <div 
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: organColors[category] || '#666' }}
                  />
                  {categoryLabels[category] || category}
                  <span className="text-gray-600">({organs.length})</span>
                </div>
                <div className="organ-list">
                  {organs.map((organ) => (
                    <div
                      key={organ.label}
                      className="organ-item"
                      onClick={() => toggleOrganVisibility(organ.label)}
                    >
                      <div
                        className="organ-color"
                        style={{ 
                          backgroundColor: organColors[organ.category] || '#666',
                          opacity: visibleOrgans.has(organ.label) ? 1 : 0.3
                        }}
                      />
                      <span 
                        className="organ-name"
                        style={{ 
                          opacity: visibleOrgans.has(organ.label) ? 1 : 0.5 
                        }}
                      >
                        {organ.name_cn || organ.name}
                      </span>
                      <span className="organ-toggle">
                        {visibleOrgans.has(organ.label) ? (
                          <Eye className="w-4 h-4" />
                        ) : (
                          <EyeOff className="w-4 h-4" />
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
      
      {/* 统计信息 */}
      {organList.length > 0 && (
        <div className="sidebar-section border-t border-border">
          <div className="text-xs text-gray-500">
            共检测到 {organList.length} 个结构
            <br />
            当前显示 {visibleOrgans.size} 个
          </div>
        </div>
      )}
    </div>
  );
};

export default Sidebar;

/**
 * 四视图布局组件
 */

import React from 'react';
import SliceViewer from '../viewers/SliceViewer';
import Volume3DViewer from '../viewers/Volume3DViewer';

export const QuadViewLayout: React.FC = () => {
  return (
    <div className="grid grid-cols-2 grid-rows-2 gap-2 h-full p-2">
      {/* Axial 视图 - 左上 */}
      <SliceViewer plane="axial" className="min-h-0" />
      
      {/* Coronal 视图 - 右上 */}
      <SliceViewer plane="coronal" className="min-h-0" />
      
      {/* Sagittal 视图 - 左下 */}
      <SliceViewer plane="sagittal" className="min-h-0" />
      
      {/* 3D 视图 - 右下 */}
      <Volume3DViewer className="min-h-0" />
    </div>
  );
};

export default QuadViewLayout;

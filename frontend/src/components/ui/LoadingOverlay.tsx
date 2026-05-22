/**
 * 加载遮罩组件
 */

import React, { useEffect, useMemo, useState } from 'react';
import { useLoadingStore } from '../../store/viewerStore';

export const LoadingOverlay: React.FC = () => {
  const { isLoading, message, progress, startedAt } = useLoadingStore();
  const [now, setNow] = useState<number>(() => Date.now());

  useEffect(() => {
    if (!isLoading) return;
    const t = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(t);
  }, [isLoading]);

  const elapsedMs = Math.max(0, now - (startedAt ?? now));
  const elapsedSec = Math.floor(elapsedMs / 1000);
  const mm = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
  const ss = String(elapsedSec % 60).padStart(2, '0');

  const phaseHint = useMemo(() => {
    const msg = (message || '').toLowerCase();
    const isSegment = msg.includes('分割') || msg.includes('segment');
    const isUpload = msg.includes('上传') || msg.includes('upload');
    const isExample = msg.includes('下载') || msg.includes('示例') || msg.includes('example');
    if (isSegment) {
      if (elapsedSec < 5) return '正在准备请求…';
      if (elapsedSec < 15) return '正在发送到推理服务…';
      if (elapsedSec < 120) return '推理中（GPU 计算中）…';
      return '推理较久：可能数据较大/服务繁忙，请耐心等待…';
    }
    if (isUpload) {
      if (elapsedSec < 5) return '正在读取并上传文件…';
      return '上传中（大文件可能需要更久）…';
    }
    if (isExample) {
      if (elapsedSec < 5) return '正在连接下载源…';
      return '下载中（可能受网络波动影响）…';
    }
    return elapsedSec < 5 ? '正在处理…' : '处理中，请稍候…';
  }, [elapsedSec, message]);

  const syntheticProgress = useMemo(() => {
    if (progress > 0 && progress < 100) return progress;
    const msg = (message || '').toLowerCase();
    const isSegment = msg.includes('分割') || msg.includes('segment');
    const isUpload = msg.includes('上传') || msg.includes('upload');
    const cap = isSegment ? 95 : isUpload ? 90 : 85;
    // 缓动增长：越到后面越慢，避免“到 99% 卡住”
    const t = elapsedSec;
    const value = cap * (1 - Math.exp(-t / 18));
    return Math.max(2, Math.min(cap, Math.floor(value)));
  }, [elapsedSec, message, progress]);

  if (!isLoading) return null;
  
  return (
    <div className="loading-overlay">
      <div className="spinner" />
      <p className="mt-4 text-white font-medium">{message || '处理中...'}</p>
      <p className="mt-2 text-white/70 text-xs">
        {phaseHint}（已用时 {mm}:{ss}）
      </p>
      {syntheticProgress > 0 && syntheticProgress < 100 && (
        <div className="progress-bar">
          <div 
            className="progress-bar-fill" 
            style={{ width: `${syntheticProgress}%` }}
          />
        </div>
      )}
    </div>
  );
};

export default LoadingOverlay;

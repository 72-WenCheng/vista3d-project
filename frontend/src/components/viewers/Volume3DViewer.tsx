/**
 * 3D 体渲染查看器
 * 使用 Three.js 渲染分割结果的真实 3D 网格
 */

import React, { useRef, useEffect, useState, useCallback } from 'react';
import * as THREE from 'three';
import { useViewerStore, useLoadingStore } from '../../store/viewerStore';
import { get3DPreview } from '../../services/api';
import { Box, RotateCcw, ZoomIn, ZoomOut, Lightbulb } from 'lucide-react';

// 器官颜色映射 (RGB)
const organColors: Record<string, number> = {
  spleen: 0xe91e63,
  liver: 0x8b4513,
  kidney_right: 0xff5722,
  kidney_left: 0xff9800,
  stomach: 0xffeb3b,
  pancreas: 0x9c27b0,
  heart: 0xf44336,
  aorta: 0xe91e63,
  inferior_vena_cava: 0x3f51b5,
  portal_vein_and_splenic_vein: 0x673ab7,
  gallbladder: 0x4caf50,
  esophagus: 0x795548,
  adrenal_gland_right: 0xffc107,
  adrenal_gland_left: 0xffa000,
  lung_upper_lobe_left: 0x2196f3,
  lung_lower_lobe_left: 0x1976d2,
  lung_upper_lobe_right: 0x03a9f4,
  lung_middle_lobe_right: 0x0288d1,
  lung_lower_lobe_right: 0x0277bd,
  vertebrae: 0xffffff,
  rib: 0xeeeeee,
  duodenum: 0xcddc39,
  small_bowel: 0x8bc34a,
  colon: 0x689f38,
  urinary_bladder: 0xffeb3b,
  face: 0xffccbc,
};

// 获取默认颜色
const getOrganColor = (name: string, index: number): number => {
  if (organColors[name]) return organColors[name];
  // 根据 index 生成不同颜色
  const hue = (index * 137.5) % 360;
  return new THREE.Color().setHSL(hue / 360, 0.7, 0.5).getHex();
};

export const Volume3DViewer: React.FC<{ className?: string }> = ({ className }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const meshGroupRef = useRef<THREE.Group | null>(null);
  const frameIdRef = useRef<number>(0);
  
  const [meshData, setMeshData] = useState<any>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [lastMouse, setLastMouse] = useState({ x: 0, y: 0 });
  const [showWireframe, setShowWireframe] = useState(false);
  const [opacity, setOpacity] = useState(0.8);
  
  const { currentMask, visibleOrgans } = useViewerStore();
  const { setLoading } = useLoadingStore();
  
  // 初始化 Three.js 场景
  useEffect(() => {
    if (!containerRef.current) return;
    
    const container = containerRef.current;
    const width = container.clientWidth;
    const height = container.clientHeight;
    
    // 创建场景
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0a0a15);
    sceneRef.current = scene;
    
    // 创建相机
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 2000);
    camera.position.set(0, 0, 300);
    camera.lookAt(0, 0, 0);
    cameraRef.current = camera;
    
    // 创建渲染器
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(window.devicePixelRatio);
    container.appendChild(renderer.domElement);
    rendererRef.current = renderer;
    
    // 添加光源
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.5);
    scene.add(ambientLight);
    
    const directionalLight1 = new THREE.DirectionalLight(0xffffff, 0.8);
    directionalLight1.position.set(1, 1, 1);
    scene.add(directionalLight1);
    
    const directionalLight2 = new THREE.DirectionalLight(0xffffff, 0.4);
    directionalLight2.position.set(-1, -1, -1);
    scene.add(directionalLight2);
    
    // 创建网格组
    const meshGroup = new THREE.Group();
    scene.add(meshGroup);
    meshGroupRef.current = meshGroup;
    
    // 添加网格参考线
    const gridHelper = new THREE.GridHelper(200, 20, 0x1a1a2e, 0x1a1a2e);
    gridHelper.rotation.x = Math.PI / 2;
    scene.add(gridHelper);
    
    // 添加坐标轴辅助
    const axesHelper = new THREE.AxesHelper(50);
    scene.add(axesHelper);
    
    // 渲染循环
    const animate = () => {
      frameIdRef.current = requestAnimationFrame(animate);
      renderer.render(scene, camera);
    };
    animate();
    
    // 窗口大小调整
    const handleResize = () => {
      if (!containerRef.current) return;
      const w = containerRef.current.clientWidth;
      const h = containerRef.current.clientHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    
    window.addEventListener('resize', handleResize);
    
    // 清理
    return () => {
      window.removeEventListener('resize', handleResize);
      cancelAnimationFrame(frameIdRef.current);
      renderer.dispose();
      container.removeChild(renderer.domElement);
    };
  }, []);
  
  // 加载 3D 预览数据
  useEffect(() => {
    if (!currentMask) {
      setMeshData(null);
      return;
    }
    
    const load3D = async () => {
      try {
        setLoading(true, '正在生成 3D 预览...');
        const data = await get3DPreview(currentMask.mask_id);
        setMeshData(data);
      } catch (error) {
        console.error('加载 3D 预览失败:', error);
      } finally {
        setLoading(false);
      }
    };
    
    load3D();
  }, [currentMask, setLoading]);
  
  // 根据数据创建网格
  useEffect(() => {
    if (!meshGroupRef.current || !sceneRef.current) return;
    
    // 清除旧网格
    const meshGroup = meshGroupRef.current;
    while (meshGroup.children.length > 0) {
      const child = meshGroup.children[0];
      if (child instanceof THREE.Mesh) {
        child.geometry.dispose();
        if (Array.isArray(child.material)) {
          child.material.forEach(m => m.dispose());
        } else {
          child.material.dispose();
        }
      }
      meshGroup.remove(child);
    }
    
    if (!meshData?.meshes) return;
    
    // 计算所有顶点的边界框来居中模型
    let minX = Infinity, minY = Infinity, minZ = Infinity;
    let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
    
    Object.values(meshData.meshes).forEach((mesh: any) => {
      if (!mesh.vertices) return;
      mesh.vertices.forEach((v: number[]) => {
        minX = Math.min(minX, v[0]);
        minY = Math.min(minY, v[1]);
        minZ = Math.min(minZ, v[2]);
        maxX = Math.max(maxX, v[0]);
        maxY = Math.max(maxY, v[1]);
        maxZ = Math.max(maxZ, v[2]);
      });
    });
    
    const centerX = (minX + maxX) / 2;
    const centerY = (minY + maxY) / 2;
    const centerZ = (minZ + maxZ) / 2;
    const size = Math.max(maxX - minX, maxY - minY, maxZ - minZ);
    const scale = 150 / size; // 缩放到合适大小
    
    // 创建每个器官的网格
    let meshIndex = 0;
    Object.entries(meshData.meshes).forEach(([labelStr, meshInfo]: [string, any]) => {
      const label = parseInt(labelStr);
      if (!meshInfo.vertices || !meshInfo.faces || meshInfo.vertices.length === 0) return;
      
      // 创建几何体
      const geometry = new THREE.BufferGeometry();
      
      // 顶点 (居中和缩放)
      const vertices: number[] = [];
      meshInfo.vertices.forEach((v: number[]) => {
        vertices.push(
          (v[0] - centerX) * scale,
          (v[1] - centerY) * scale,
          (v[2] - centerZ) * scale
        );
      });
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
      
      // 面索引
      const indices: number[] = [];
      meshInfo.faces.forEach((f: number[]) => {
        indices.push(f[0], f[1], f[2]);
      });
      geometry.setIndex(indices);
      
      // 计算法线
      geometry.computeVertexNormals();
      
      // 获取颜色
      const color = getOrganColor(meshInfo.name, meshIndex);
      
      // 创建材质
      const material = new THREE.MeshPhongMaterial({
        color: color,
        transparent: true,
        opacity: opacity,
        side: THREE.DoubleSide,
        wireframe: showWireframe,
        shininess: 30,
      });
      
      // 创建网格
      const mesh = new THREE.Mesh(geometry, material);
      mesh.userData = { label, name: meshInfo.name, name_cn: meshInfo.name_cn };
      mesh.visible = visibleOrgans.has(label);
      meshGroup.add(mesh);
      
      meshIndex++;
    });
    
  }, [meshData, showWireframe, opacity]);
  
  // 更新可见性
  useEffect(() => {
    if (!meshGroupRef.current) return;
    
    meshGroupRef.current.children.forEach((child) => {
      if (child instanceof THREE.Mesh) {
        const label = child.userData.label;
        child.visible = visibleOrgans.has(label);
      }
    });
  }, [visibleOrgans]);
  
  // 更新透明度和线框模式
  useEffect(() => {
    if (!meshGroupRef.current) return;
    
    meshGroupRef.current.children.forEach((child) => {
      if (child instanceof THREE.Mesh) {
        const mat = child.material as THREE.MeshPhongMaterial;
        mat.opacity = opacity;
        mat.wireframe = showWireframe;
        mat.needsUpdate = true;
      }
    });
  }, [opacity, showWireframe]);
  
  // 鼠标拖拽旋转
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    setIsDragging(true);
    setLastMouse({ x: e.clientX, y: e.clientY });
  }, []);
  
  const handleMouseMove = useCallback((e: React.MouseEvent) => {
    if (!isDragging || !meshGroupRef.current) return;
    
    const deltaX = e.clientX - lastMouse.x;
    const deltaY = e.clientY - lastMouse.y;
    
    meshGroupRef.current.rotation.y += deltaX * 0.01;
    meshGroupRef.current.rotation.x += deltaY * 0.01;
    
    setLastMouse({ x: e.clientX, y: e.clientY });
  }, [isDragging, lastMouse]);
  
  const handleMouseUp = useCallback(() => {
    setIsDragging(false);
  }, []);
  
  // 滚轮缩放
  const handleWheel = useCallback((e: React.WheelEvent) => {
    e.preventDefault();
    if (!cameraRef.current) return;
    
    const delta = e.deltaY > 0 ? 20 : -20;
    const newZ = cameraRef.current.position.z + delta;
    cameraRef.current.position.z = Math.max(100, Math.min(600, newZ));
  }, []);
  
  // 重置视图
  const resetView = useCallback(() => {
    if (meshGroupRef.current) {
      meshGroupRef.current.rotation.set(0, 0, 0);
    }
    if (cameraRef.current) {
      cameraRef.current.position.set(0, 0, 300);
    }
  }, []);
  
  // 缩放控制
  const zoomIn = useCallback(() => {
    if (!cameraRef.current) return;
    cameraRef.current.position.z = Math.max(100, cameraRef.current.position.z - 30);
  }, []);
  
  const zoomOut = useCallback(() => {
    if (!cameraRef.current) return;
    cameraRef.current.position.z = Math.min(600, cameraRef.current.position.z + 30);
  }, []);
  
  return (
    <div className={`viewer-container volume3d relative ${className}`}>
      {/* 视图标签 */}
      <div className="viewer-label volume3d">
        <Box className="inline w-4 h-4 mr-1" />
        3D Volume
      </div>
      
      {/* 控制按钮 */}
      <div className="absolute top-2 right-2 flex gap-1 z-10">
        <button 
          className="btn-icon" 
          onClick={zoomIn}
          title="放大"
        >
          <ZoomIn className="w-4 h-4" />
        </button>
        <button 
          className="btn-icon" 
          onClick={zoomOut}
          title="缩小"
        >
          <ZoomOut className="w-4 h-4" />
        </button>
        <button 
          className={`btn-icon ${showWireframe ? 'bg-primary' : ''}`}
          onClick={() => setShowWireframe(!showWireframe)}
          title="线框模式"
        >
          <Lightbulb className="w-4 h-4" />
        </button>
        <button 
          className="btn-icon" 
          onClick={resetView}
          title="重置视图"
        >
          <RotateCcw className="w-4 h-4" />
        </button>
      </div>
      
      {/* 透明度滑块 */}
      <div className="absolute bottom-10 left-2 right-2 flex items-center gap-2 z-10">
        <span className="text-xs text-white/60">透明度</span>
        <input
          type="range"
          min="0.1"
          max="1"
          step="0.1"
          value={opacity}
          onChange={(e) => setOpacity(parseFloat(e.target.value))}
          className="flex-1 h-1 bg-white/20 rounded-lg appearance-none cursor-pointer"
        />
        <span className="text-xs text-white/60 w-8">{Math.round(opacity * 100)}%</span>
      </div>
      
      {/* Three.js 容器 */}
      <div
        ref={containerRef}
        className="w-full h-full cursor-grab active:cursor-grabbing"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
      />
      
      {/* 无数据时的占位符 */}
      {!meshData && (
        <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
          <span className="text-white/50 text-sm">3D 视图</span>
          <span className="text-white/30 text-xs">(分割完成后显示)</span>
        </div>
      )}
      
      {/* 提示信息 */}
      <div className="absolute bottom-2 left-2 text-xs text-white/50">
        拖拽旋转 | 滚轮缩放
      </div>
    </div>
  );
};

export default Volume3DViewer;

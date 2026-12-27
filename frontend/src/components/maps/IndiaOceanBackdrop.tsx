import { Suspense, useEffect, useMemo, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { Environment, useAnimations, useGLTF } from '@react-three/drei';
import * as THREE from 'three';

const OCEAN_GLTF_URL = '/models/ocean_wave/scene.gltf';

function OceanWaveModel({ reducedMotion }: { reducedMotion: boolean }) {
  const gltf = useGLTF(OCEAN_GLTF_URL);
  const { actions, names } = useAnimations(gltf.animations, gltf.scene);

  const normalized = useMemo(() => {
    const scene = gltf.scene;
    scene.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(scene);
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    box.getCenter(center);
    box.getSize(size);

    const maxDim = Math.max(size.x, size.y, size.z) || 1;
    const scale = 11.0 / maxDim;

    scene.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        const mat = mesh.material as THREE.MeshStandardMaterial;
        if (mat) {
          mat.color = new THREE.Color('#1B4D89');
          mat.roughness = 0.14;
          mat.metalness = 0.35;
          mat.envMapIntensity = 1.0;
          mat.transparent = true;
          mat.opacity = 0.92;
          mat.emissive = new THREE.Color('#071326');
          mat.emissiveIntensity = 0.45;
          mat.needsUpdate = true;
        }
      }
    });

    return {
      scale,
      offset: new THREE.Vector3(-center.x * scale, -center.y * scale, -center.z * scale),
    };
  }, [gltf.scene]);

  useEffect(() => {
    if (!names.length) return;
    const action = actions[names[0]];
    if (!action) return;
    action.reset().play();
    action.paused = reducedMotion;
    action.timeScale = 0.65;
    return () => {
      action.stop();
    };
  }, [actions, names, reducedMotion]);

  return (
    <group
      position={[normalized.offset.x, normalized.offset.y, normalized.offset.z]}
      rotation={[Math.PI / 2, 0, 0]}
      scale={[normalized.scale, normalized.scale, normalized.scale]}
    >
      <primitive object={gltf.scene} />
    </group>
  );
}

useGLTF.preload(OCEAN_GLTF_URL);

export function IndiaOceanBackdrop() {
  const [reducedMotion, setReducedMotion] = useState(false);
  const [webglOk, setWebglOk] = useState(true);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    const onChange = () => setReducedMotion(mq.matches);
    mq.addEventListener('change', onChange);
    try {
      const c = document.createElement('canvas');
      if (!c.getContext('webgl2') && !c.getContext('webgl')) setWebglOk(false);
    } catch {
      setWebglOk(false);
    }
    return () => mq.removeEventListener('change', onChange);
  }, []);

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden bg-[#030A18]">
      {webglOk ? (
        <Canvas
          dpr={[1, 1.5]}
          camera={{ position: [0, 0, 6.5], fov: 48, near: 0.1, far: 40 }}
          gl={{ antialias: true, powerPreference: 'high-performance', alpha: true }}
        >
          <color attach="background" args={['#050E1E']} />

          {/* Balanced atmospheric ocean lighting matching site ShaderGradient */}
          <ambientLight intensity={0.75} color="#3B82F6" />
          <hemisphereLight args={['#7DD3FC', '#071326', 0.95]} />
          <directionalLight position={[3.0, 4.0, 6.0]} intensity={1.85} color="#E0F2FE" />
          <directionalLight position={[-4.0, -2.5, 5.0]} intensity={1.1} color="#32D9F0" />
          <pointLight position={[0, 0, 4.5]} intensity={1.1} color="#38BDF8" distance={16} />

          <Suspense fallback={null}>
            <Environment preset="city" />
            <OceanWaveModel reducedMotion={reducedMotion} />
          </Suspense>
        </Canvas>
      ) : (
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(circle at 48% 52%, rgba(19,75,119,0.75) 0%, rgba(9,34,70,0.9) 45%, #030A18 100%)',
          }}
        />
      )}

      {/* Subtle corner vignette so waves stay bright and India district colors pop */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(circle at 50% 48%, rgba(5, 14, 30, 0.08) 40%, rgba(4, 10, 22, 0.38) 100%)',
        }}
      />

      {/* Tactile film grain overlay */}
      <div
        className="absolute inset-0 opacity-[0.05] mix-blend-overlay"
        style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")`,
          backgroundRepeat: 'repeat',
          backgroundSize: '180px 180px',
        }}
      />

      {/* Subtle oceanographic labels */}
      <div className="absolute left-[11%] bottom-[24%] font-mono text-[10px] tracking-[0.28em] text-[#7DD3FC]/40 uppercase select-none">
        Arabian Sea
      </div>
      <div className="absolute right-[13%] bottom-[27%] font-mono text-[10px] tracking-[0.28em] text-[#7DD3FC]/40 uppercase select-none">
        Bay of Bengal
      </div>
      <div className="absolute left-1/2 -translate-x-1/2 bottom-[7%] font-mono text-[10px] tracking-[0.34em] text-[#7DD3FC]/35 uppercase select-none">
        Indian Ocean
      </div>
    </div>
  );
}

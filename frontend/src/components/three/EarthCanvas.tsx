import { Suspense, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { OrbitControls, Stars, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import {
  atmosphereFragmentShader,
  atmosphereVertexShader,
  innerFresnelFragmentShader,
  innerFresnelVertexShader,
} from '@/components/three/earthShaders';

const EARTH_RADIUS = 1.85;
const EARTH_GLB_URL = '/models/earth.glb';

// Rotate 180 deg around Y from earth.glb's default Americas-facing orientation so India (~78°E) faces +Z
const INDIA_FACING_ROTATION_Y = Math.PI - 0.12;

function OrbitalTelemetry() {
  const satelliteRef = useRef<THREE.Mesh>(null);

  useFrame(({ clock }) => {
    if (!satelliteRef.current) return;
    const t = clock.getElapsedTime() * 0.35;
    const r = EARTH_RADIUS + 0.52;
    satelliteRef.current.position.set(
      Math.cos(t) * r,
      Math.sin(t) * r * 0.42,
      Math.sin(t) * r * 0.9
    );
  });

  return (
    <group rotation={[0.38, 0.25, -0.22]}>
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[EARTH_RADIUS + 0.52, 0.004, 8, 96]} />
        <meshBasicMaterial color="#32D9F0" transparent opacity={0.2} />
      </mesh>
      <mesh rotation={[Math.PI / 2.4, 0.4, 0]}>
        <torusGeometry args={[EARTH_RADIUS + 0.68, 0.003, 8, 96]} />
        <meshBasicMaterial color="#437CFF" transparent opacity={0.14} />
      </mesh>
      <mesh ref={satelliteRef}>
        <sphereGeometry args={[0.024, 10, 10]} />
        <meshBasicMaterial color="#20D6A0" />
      </mesh>
    </group>
  );
}

function NormalizedEarthGlb() {
  const gltf = useGLTF(EARTH_GLB_URL);

  const normalizedScene = useMemo(() => {
    const cloned = gltf.scene.clone(true);
    cloned.updateMatrixWorld(true);

    const box = new THREE.Box3().setFromObject(cloned);
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);

    const maxDim = Math.max(size.x, size.y, size.z) || 1;
    const targetDiameter = EARTH_RADIUS * 2;
    const scaleFactor = targetDiameter / maxDim;

    cloned.scale.multiplyScalar(scaleFactor);
    cloned.position.sub(center.multiplyScalar(scaleFactor));

    cloned.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        const mat = mesh.material as THREE.MeshStandardMaterial;
        if (mat) {
          if (mat.map) {
            mat.map.colorSpace = THREE.SRGBColorSpace;
            mat.map.anisotropy = 8;
            mat.map.needsUpdate = true;
          }
          mat.roughness = 0.78;
          mat.metalness = 0.05;
          mat.needsUpdate = true;
        }
      }
    });

    return cloned;
  }, [gltf.scene]);

  return <primitive object={normalizedScene} />;
}

function EarthLoadingShell() {
  return (
    <mesh>
      <sphereGeometry args={[EARTH_RADIUS, 32, 32]} />
      <meshPhongMaterial
        color="#0B2239"
        emissive="#081626"
        wireframe
        transparent
        opacity={0.35}
      />
    </mesh>
  );
}

interface EarthGlobeProps {
  isMobile: boolean;
  isPaused: boolean;
  onIndiaClick?: () => void;
  onIndiaHoverChange?: (hovered: boolean) => void;
}

function EarthGlobe({ isMobile, isPaused, onIndiaClick }: EarthGlobeProps) {
  const earthGroupRef = useRef<THREE.Group>(null);
  const segments = isMobile ? 48 : 64;

  const atmosphereUniforms = useMemo(
    () => ({
      uColorCyan: { value: new THREE.Color('#32D9F0') },
      uColorBlue: { value: new THREE.Color('#437CFF') },
      uColorEmerald: { value: new THREE.Color('#20D6A0') },
      uSunDirection: { value: new THREE.Vector3(3.5, 1.8, 4.0) },
      uIntensity: { value: 1.05 },
    }),
    []
  );

  const innerFresnelUniforms = useMemo(
    () => ({
      uRimColorA: { value: new THREE.Color('#437CFF') },
      uRimColorB: { value: new THREE.Color('#32D9F0') },
      uOpacity: { value: 0.36 },
    }),
    []
  );

  useFrame((_, delta) => {
    if (isPaused) return;
    if (earthGroupRef.current) {
      earthGroupRef.current.rotation.y += delta * 0.045;
    }
  });

  return (
    <group>
      {/* Slowly rotating earth.glb oriented with India facing forward initially */}
      <group ref={earthGroupRef} rotation={[0.12, INDIA_FACING_ROTATION_Y, 0]}>
        <NormalizedEarthGlb />

        {/* Clickable India region hitbox -> navigates to /dashboard/map */}
        <mesh
          position={[0.0, 0.62, -1.72]}
          rotation={[0.34, Math.PI, 0]}
          onPointerOver={(e) => {
            e.stopPropagation();
            document.body.style.cursor = 'pointer';
          }}
          onPointerOut={() => {
            document.body.style.cursor = 'auto';
          }}
          onClick={(e) => {
            e.stopPropagation();
            if (e.delta <= 5 && onIndiaClick) {
              document.body.style.cursor = 'auto';
              onIndiaClick();
            }
          }}
        >
          <circleGeometry args={[0.58, 32]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} side={THREE.DoubleSide} />
        </mesh>

        {/* Subtle surface Fresnel edge glow */}
        <mesh>
          <sphereGeometry args={[EARTH_RADIUS + 0.01, segments, segments]} />
          <shaderMaterial
            vertexShader={innerFresnelVertexShader}
            fragmentShader={innerFresnelFragmentShader}
            uniforms={innerFresnelUniforms}
            transparent
            depthWrite={false}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
      </group>

      {/* Outer atmospheric scattering halo */}
      <mesh>
        <sphereGeometry args={[EARTH_RADIUS * 1.15, segments, segments]} />
        <shaderMaterial
          vertexShader={atmosphereVertexShader}
          fragmentShader={atmosphereFragmentShader}
          uniforms={atmosphereUniforms}
          side={THREE.BackSide}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </mesh>

      {/* Subtle orbital monitoring rings */}
      <OrbitalTelemetry />
    </group>
  );
}

useGLTF.preload(EARTH_GLB_URL);

interface EarthCanvasProps {
  isMobile: boolean;
  isPaused: boolean;
  onIndiaClick?: () => void;
  onIndiaHoverChange?: (hovered: boolean) => void;
}

export function EarthCanvas({
  isMobile,
  isPaused,
  onIndiaClick,
  onIndiaHoverChange,
}: EarthCanvasProps) {
  const [controlsReady, setControlsReady] = useState(false);

  return (
    <Canvas
      dpr={[1, isMobile ? 1.35 : 1.75]}
      camera={{ position: [0, 0.95, 6.05], fov: 40, near: 0.1, far: 100 }}
      gl={{
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
      }}
      onCreated={() => setControlsReady(true)}
      className="h-full w-full touch-pan-y"
    >
      {/* Cinematic lighting setup */}
      <ambientLight intensity={0.48} color="#9BB6D9" />
      <hemisphereLight args={['#32D9F0', '#050914', 0.4]} />
      <directionalLight position={[5.5, 3.2, 5.5]} intensity={1.9} color="#F4F8FC" />
      <directionalLight position={[-4.5, -2.0, -3.5]} intensity={0.55} color="#32D9F0" />

      <Stars
        radius={40}
        depth={30}
        count={isMobile ? 600 : 1200}
        factor={2.2}
        saturation={0.2}
        fade
        speed={0.4}
      />

      <Suspense fallback={<EarthLoadingShell />}>
        <EarthGlobe
          isMobile={isMobile}
          isPaused={isPaused}
          onIndiaClick={onIndiaClick}
          onIndiaHoverChange={onIndiaHoverChange}
        />
      </Suspense>

      {controlsReady && (
        <OrbitControls
          enablePan={false}
          enableZoom
          minDistance={4.0}
          maxDistance={8.6}
          rotateSpeed={0.55}
          zoomSpeed={0.85}
          enableDamping
          dampingFactor={0.06}
        />
      )}
    </Canvas>
  );
}

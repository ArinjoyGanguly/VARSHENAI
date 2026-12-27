import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';

const VERTEX_SHADER = /* glsl */ `
  uniform float uTime;
  uniform float uSpeed;
  uniform float uDensity;
  uniform float uStrength;

  varying vec2 vUv;
  varying float vElevation;
  varying vec3 vNormalDir;
  varying vec3 vViewDir;

  // Classic 2D simplex-style hash & noise for organic waterPlane ripples
  vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 permute(vec4 x) { return mod289(((x * 34.0) + 1.0) * x); }
  vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }

  float snoise(vec3 v) {
    const vec2 C = vec2(1.0 / 6.0, 1.0 / 3.0);
    const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
    vec3 i  = floor(v + dot(v, C.yyy));
    vec3 x0 = v - i + dot(i, C.xxx);
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    vec3 x1 = x0 - i1 + C.xxx;
    vec3 x2 = x0 - i2 + C.yyy;
    vec3 x3 = x0 - D.yyy;
    i = mod289(i);
    vec4 p = permute(permute(permute(
              i.z + vec4(0.0, i1.z, i2.z, 1.0))
            + i.y + vec4(0.0, i1.y, i2.y, 1.0))
            + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    float n_ = 0.142857142857;
    vec3 ns = n_ * D.wyz - D.xzx;
    vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
    vec4 x_ = floor(j * ns.z);
    vec4 y_ = floor(j - 7.0 * x_);
    vec4 x = x_ * ns.x + ns.yyyy;
    vec4 y = y_ * ns.x + ns.yyyy;
    vec4 h = 1.0 - abs(x) - abs(y);
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    vec4 s0 = floor(b0) * 2.0 + 1.0;
    vec4 s1 = floor(b1) * 2.0 + 1.0;
    vec4 sh = -step(h, vec4(0.0));
    vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
    p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
    vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
  }

  float waterHeight(vec2 p, float t) {
    float n1 = snoise(vec3(p * uDensity * 0.85, t * 0.55));
    float n2 = snoise(vec3(p * uDensity * 1.7 + vec2(3.1, 1.7), t * 0.4 + 2.0)) * 0.45;
    return (n1 + n2) * uStrength * 0.24;
  }

  void main() {
    vUv = uv;
    float t = uTime * uSpeed;
    vec3 pos = position;

    float h = waterHeight(pos.xy, t);
    float eps = 0.035;
    float hx = waterHeight(pos.xy + vec2(eps, 0.0), t);
    float hy = waterHeight(pos.xy + vec2(0.0, eps), t);

    pos.z += h;
    vElevation = h;

    vec3 localNormal = normalize(vec3((h - hx) / eps, (h - hy) / eps, 1.0));
    vNormalDir = normalize(normalMatrix * localNormal);

    vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
    vViewDir = normalize(-mvPos.xyz);
    gl_Position = projectionMatrix * mvPos;
  }
`;

const FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uColor1;
  uniform vec3 uColor2;
  uniform vec3 uColor3;
  uniform float uBrightness;
  uniform float uReflection;
  uniform float uTime;

  varying vec2 vUv;
  varying float vElevation;
  varying vec3 vNormalDir;
  varying vec3 vViewDir;

  float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }

  void main() {
    // 3-stop waterPlane gradient: #071326 (trough) -> #1E56A0 (mid) -> #38BDF8 (crest)
    float crest = clamp(vElevation * 1.6 + 0.5, 0.0, 1.0);
    vec3 baseColor = mix(uColor3, uColor1, smoothstep(0.05, 0.56, crest));
    baseColor = mix(baseColor, uColor2, smoothstep(0.40, 0.94, crest));

    // Subtle 3D city-preset specular & fresnel lighting
    vec3 lightDir = normalize(vec3(0.45, 0.75, 0.65));
    float diff = max(dot(vNormalDir, lightDir), 0.0);
    vec3 halfDir = normalize(lightDir + vViewDir);
    float spec = pow(max(dot(vNormalDir, halfDir), 0.0), 28.0);
    float fresnel = pow(1.0 - max(dot(vNormalDir, vViewDir), 0.0), 3.0);

    vec3 lit = baseColor * (0.72 + 0.44 * diff)
             + uColor2 * (spec * (0.30 + uReflection * 1.5))
             + uColor1 * (fresnel * 0.28);

    lit *= uBrightness;

    // Tactile cinematic film grain (grain=on)
    float grain = (hash12(gl_FragCoord.xy + fract(uTime) * 60.0) - 0.5) * 0.075;
    lit = clamp(lit + grain, 0.0, 1.0);

    gl_FragColor = vec4(lit, 1.0);
  }
`;

function WaterPlaneMesh({ reducedMotion }: { reducedMotion: boolean }) {
  const materialRef = useRef<THREE.ShaderMaterial>(null);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 8.0 },
      uSpeed: { value: 0.3 },
      uDensity: { value: 1.5 },
      uStrength: { value: 1.5 },
      uColor1: { value: new THREE.Color('#1B4D89') },
      uColor2: { value: new THREE.Color('#2E90FA') },
      uColor3: { value: new THREE.Color('#071326') },
      uBrightness: { value: 1.0 },
      uReflection: { value: 0.1 },
    }),
    []
  );

  useFrame((_, delta) => {
    if (!reducedMotion && materialRef.current) {
      materialRef.current.uniforms.uTime.value += Math.min(delta, 0.05);
    }
  });

  // rotationX=50°, rotationY=0°, rotationZ=-60°
  const rotX = THREE.MathUtils.degToRad(50);
  const rotZ = THREE.MathUtils.degToRad(-60);

  return (
    <mesh rotation={[rotX, 0, rotZ]} position={[0, 0, 0]} scale={[2.4, 2.4, 1]}>
      <planeGeometry args={[4, 4, 128, 128]} />
      <shaderMaterial
        ref={materialRef}
        vertexShader={VERTEX_SHADER}
        fragmentShader={FRAGMENT_SHADER}
        uniforms={uniforms}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function RainStreaks({ reducedMotion }: { reducedMotion: boolean }) {
  const geomRef = useRef<THREE.BufferGeometry>(null);
  const count = 240;

  const { positions, speeds, lengths } = useMemo(() => {
    const pos = new Float32Array(count * 6);
    const spd = new Float32Array(count);
    const len = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      // Deterministic pseudo-random distribution (no Math.random SSR/lint issues)
      const s1 = Math.sin(i * 12.9898) * 43758.5453;
      const s2 = Math.sin(i * 78.233) * 43758.5453;
      const s3 = Math.sin(i * 39.425) * 43758.5453;
      const rx = s1 - Math.floor(s1);
      const ry = s2 - Math.floor(s2);
      const rz = s3 - Math.floor(s3);

      const x = (rx - 0.5) * 7.5;
      const y = (ry - 0.5) * 5.2;
      const z = (rz - 0.5) * 2.4 + 0.6;
      const streakLen = 0.11 + rz * 0.14;
      spd[i] = 1.8 + rx * 1.6;
      len[i] = streakLen;

      const idx = i * 6;
      pos[idx] = x;
      pos[idx + 1] = y;
      pos[idx + 2] = z;
      pos[idx + 3] = x - streakLen * 0.16;
      pos[idx + 4] = y - streakLen;
      pos[idx + 5] = z;
    }
    return { positions: pos, speeds: spd, lengths: len };
  }, []);

  useFrame((_, delta) => {
    if (reducedMotion || !geomRef.current) return;
    const attr = geomRef.current.getAttribute('position') as THREE.BufferAttribute;
    const arr = attr.array as Float32Array;
    const dt = Math.min(delta, 0.05);

    for (let i = 0; i < count; i++) {
      const idx = i * 6;
      const dy = speeds[i] * dt;
      const dx = dy * 0.16;
      arr[idx] -= dx;
      arr[idx + 1] -= dy;
      arr[idx + 3] -= dx;
      arr[idx + 4] -= dy;

      if (arr[idx + 1] < -2.7) {
        const streakLen = lengths[i];
        arr[idx + 1] = 2.7;
        arr[idx + 4] = 2.7 - streakLen;
        arr[idx] = ((i * 0.6180339887) % 1 - 0.5) * 7.5;
        arr[idx + 3] = arr[idx] - streakLen * 0.16;
      }
    }
    attr.needsUpdate = true;
  });

  return (
    <lineSegments>
      <bufferGeometry ref={geomRef}>
        <bufferAttribute attach="attributes-position" args={[positions, 3]} />
      </bufferGeometry>
      <lineBasicMaterial color="#7DD3FC" transparent opacity={0.28} depthWrite={false} />
    </lineSegments>
  );
}

export function ShaderGradientBackground({ className = '' }: { className?: string }) {
  const [reducedMotion, setReducedMotion] = useState(false);
  const [webglOk, setWebglOk] = useState(true);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    const onChange = () => setReducedMotion(mq.matches);
    mq.addEventListener('change', onChange);

    try {
      const canvas = document.createElement('canvas');
      const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
      if (!gl) setWebglOk(false);
    } catch {
      setWebglOk(false);
    }

    return () => mq.removeEventListener('change', onChange);
  }, []);

  // Camera placed from cAzimuthAngle=180°, cPolarAngle=80°, cDistance=2.8, cameraZoom=9.1
  const polar = THREE.MathUtils.degToRad(80);
  const azimuth = THREE.MathUtils.degToRad(180);
  const dist = 2.8;
  const camX = dist * Math.sin(polar) * Math.sin(azimuth);
  const camY = dist * Math.cos(polar);
  const camZ = dist * Math.sin(polar) * Math.cos(azimuth);

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none fixed inset-0 z-0 overflow-hidden bg-[#000000] ${className}`}
    >
      {webglOk ? (
        <Canvas
          dpr={[1, 1.5]}
          camera={{ position: [camX, camY, camZ], fov: 45, zoom: 1.45, near: 0.1, far: 50 }}
          gl={{ antialias: true, powerPreference: 'high-performance', alpha: false }}
        >
          <color attach="background" args={['#030916']} />
          <WaterPlaneMesh reducedMotion={reducedMotion} />
          <RainStreaks reducedMotion={reducedMotion} />
        </Canvas>
      ) : (
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(ellipse at 65% 35%, rgba(46,144,250,0.42), rgba(27,77,137,0.32) 45%, #071326 75%, #030712 100%)',
          }}
        />
      )}
      {/* Subtle dark atmospheric scrim so VARSHAAI typography stays crisp */}
      <div className="absolute inset-0 bg-gradient-to-b from-[#050914]/35 via-[#050914]/25 to-[#050914]/55" />
      {/* Fine SVG fractal noise overlay for tactile executive finish */}
      <div
        className="absolute inset-0 opacity-[0.055] mix-blend-overlay"
        style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")`,
          backgroundRepeat: 'repeat',
          backgroundSize: '180px 180px',
        }}
      />
    </div>
  );
}

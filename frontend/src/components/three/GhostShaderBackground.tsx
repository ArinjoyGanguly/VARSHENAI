import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';

const ghostVertexShader = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

const ghostFragmentShader = /* glsl */ `
  uniform float uTime;
  uniform vec2 uResolution;
  uniform vec2 uMouse;

  varying vec2 vUv;

  // Smooth 2D simplex-style value noise for lightweight silk/ghost ribbons
  float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
  }

  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash(i);
    float b = hash(i + vec2(1.0, 0.0));
    float c = hash(i + vec2(0.0, 1.0));
    float d = hash(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
  }

  float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
    for (int i = 0; i < 4; i++) {
      v += a * noise(p);
      p = rot * p * 1.9 + vec2(1.7, 9.2);
      a *= 0.5;
    }
    return v;
  }

  void main() {
    vec2 uv = vUv;
    float aspect = uResolution.x / max(1.0, uResolution.y);
    vec2 st = (uv - 0.5) * vec2(aspect, 1.0);

    // Subtle mouse drift
    vec2 mouseOffset = (uMouse - 0.5) * 0.16;
    float t = uTime * 0.16;

    // Domain-warped flowing "flutter ghost" curtains
    vec2 q = vec2(
      fbm(st * 1.25 + vec2(t * 0.6, -t * 0.3) + mouseOffset),
      fbm(st * 1.35 + vec2(-t * 0.4, t * 0.5))
    );

    float r = fbm(st * 1.5 + 1.8 * q + vec2(t * 0.35, t * 0.25));

    // Ethereal folded ribbon bands (ghostly silk flutter)
    float ribbon1 = exp(-abs(st.y * 1.6 - (q.x - 0.45) * 1.35 + sin(st.x * 2.2 + t * 2.1) * 0.18) * 4.2);
    float ribbon2 = exp(-abs(st.y * 1.4 + (q.y - 0.52) * 1.25 - cos(st.x * 1.8 - t * 1.7) * 0.22) * 3.6);
    float mist = smoothstep(0.28, 0.88, r);

    vec3 colMidnight = vec3(0.0196, 0.0353, 0.0784); // #050914
    vec3 colNavy     = vec3(0.0314, 0.0863, 0.1490); // #081626
    vec3 colBlue     = vec3(0.2627, 0.4863, 1.0000); // #437CFF
    vec3 colCyan     = vec3(0.1961, 0.8510, 0.9412); // #32D9F0
    vec3 colEmerald  = vec3(0.1255, 0.8392, 0.6275); // #20D6A0

    vec3 color = mix(colMidnight, colNavy, mist * 0.65);
    color += colBlue * ribbon1 * 0.24;
    color += colCyan * (ribbon1 * 0.18 + ribbon2 * 0.20);
    color += colEmerald * (ribbon2 * 0.16 + mist * ribbon1 * 0.14);

    // Soft vignette so edges blend cleanly into #050914
    float vignette = smoothstep(1.15, 0.18, length(st * vec2(0.75, 0.95)));
    color = mix(colMidnight, color, vignette);

    gl_FragColor = vec4(color, 1.0);
  }
`;

function GhostQuad({ active }: { active: boolean }) {
  const matRef = useRef<THREE.ShaderMaterial>(null);
  const mouseTarget = useRef(new THREE.Vector2(0.5, 0.5));

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uResolution: { value: new THREE.Vector2(1440, 900) },
      uMouse: { value: new THREE.Vector2(0.5, 0.5) },
    }),
    []
  );

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      mouseTarget.current.set(
        e.clientX / Math.max(1, window.innerWidth),
        1.0 - e.clientY / Math.max(1, window.innerHeight)
      );
    };
    const onResize = () => {
      uniforms.uResolution.value.set(window.innerWidth, window.innerHeight);
    };
    onResize();
    window.addEventListener('pointermove', onMove, { passive: true });
    window.addEventListener('resize', onResize, { passive: true });
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('resize', onResize);
    };
  }, [uniforms]);

  useFrame((_, delta) => {
    if (!active || !matRef.current) return;
    matRef.current.uniforms.uTime.value += Math.min(delta, 0.05);
    matRef.current.uniforms.uMouse.value.lerp(mouseTarget.current, 0.04);
  });

  return (
    <mesh frustumCulled={false}>
      <planeGeometry args={[2, 2]} />
      <shaderMaterial
        ref={matRef}
        vertexShader={ghostVertexShader}
        fragmentShader={ghostFragmentShader}
        uniforms={uniforms}
        depthWrite={false}
        depthTest={false}
      />
    </mesh>
  );
}

export function GhostShaderBackground({ className = '' }: { className?: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [webglOk, setWebglOk] = useState(true);
  const [isVisible, setIsVisible] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener('change', onChange);

    try {
      const canvas = document.createElement('canvas');
      const ok = Boolean(window.WebGLRenderingContext && (canvas.getContext('webgl2') || canvas.getContext('webgl')));
      setWebglOk(ok);
    } catch {
      setWebglOk(false);
    }

    const obs = new IntersectionObserver(
      (entries) => {
        if (entries[0]) setIsVisible(entries[0].isIntersecting);
      },
      { threshold: 0.05 }
    );
    if (containerRef.current) obs.observe(containerRef.current);

    return () => {
      mq.removeEventListener('change', onChange);
      obs.disconnect();
    };
  }, []);

  return (
    <div ref={containerRef} className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}>
      {webglOk ? (
        <Canvas
          dpr={1}
          orthographic
          camera={{ position: [0, 0, 1], zoom: 1 }}
          gl={{ antialias: false, alpha: false, powerPreference: 'low-power' }}
          className="h-full w-full opacity-90"
        >
          <GhostQuad active={isVisible && !reducedMotion} />
        </Canvas>
      ) : (
        <div
          className="h-full w-full"
          style={{
            background:
              'radial-gradient(65% 55% at 70% 35%, rgba(50,217,240,0.16) 0%, rgba(67,124,255,0.12) 38%, rgba(32,214,160,0.08) 65%, #050914 100%)',
          }}
        />
      )}
    </div>
  );
}

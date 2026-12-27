export const atmosphereVertexShader = /* glsl */ `
  varying vec3 vNormal;
  varying vec3 vWorldPosition;

  void main() {
    vNormal = normalize(normalMatrix * normal);
    vec4 worldPosition = modelMatrix * vec4(position, 1.0);
    vWorldPosition = worldPosition.xyz;
    gl_Position = projectionMatrix * viewMatrix * worldPosition;
  }
`;

export const atmosphereFragmentShader = /* glsl */ `
  uniform vec3 uColorCyan;
  uniform vec3 uColorBlue;
  uniform vec3 uColorEmerald;
  uniform vec3 uSunDirection;
  uniform float uIntensity;

  varying vec3 vNormal;
  varying vec3 vWorldPosition;

  void main() {
    // BackSide outer atmosphere sphere: vector from camera to fragment aligns with outward normal behind Earth
    vec3 worldNormal = normalize(vWorldPosition);
    vec3 viewToFrag = normalize(vWorldPosition - cameraPosition);
    float limb = pow(clamp(dot(worldNormal, viewToFrag), 0.0, 1.0), 2.5);

    // Directional solar scattering across the atmospheric limb
    float sunFactor = smoothstep(-0.35, 0.85, dot(worldNormal, normalize(uSunDirection)));

    // Gradient blend between atmospheric blue, cyan, and subtle emerald scatter
    vec3 baseAtmosphere = mix(uColorBlue, uColorCyan, clamp(limb * 2.2 + sunFactor * 0.25, 0.0, 1.0));
    vec3 finalColor = mix(baseAtmosphere, uColorEmerald, sunFactor * 0.22);

    float alpha = limb * 2.4 * (0.35 + 0.65 * sunFactor) * uIntensity;
    gl_FragColor = vec4(finalColor, clamp(alpha, 0.0, 0.82));
  }
`;

export const innerFresnelVertexShader = /* glsl */ `
  varying vec3 vNormal;
  varying vec3 vViewDir;

  void main() {
    vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
    vNormal = normalize(normalMatrix * normal);
    vViewDir = normalize(-mvPosition.xyz);
    gl_Position = projectionMatrix * mvPosition;
  }
`;

export const innerFresnelFragmentShader = /* glsl */ `
  uniform vec3 uRimColorA;
  uniform vec3 uRimColorB;
  uniform float uOpacity;

  varying vec3 vNormal;
  varying vec3 vViewDir;

  void main() {
    float ndotv = clamp(dot(normalize(vNormal), normalize(vViewDir)), 0.0, 1.0);
    float fresnel = pow(1.0 - ndotv, 4.0);
    vec3 color = mix(uRimColorA, uRimColorB, fresnel);
    gl_FragColor = vec4(color, fresnel * uOpacity);
  }
`;

export const cloudLayerVertexShader = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vViewDir;

  void main() {
    vUv = uv;
    vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
    vNormal = normalize(normalMatrix * normal);
    vViewDir = normalize(-mvPosition.xyz);
    gl_Position = projectionMatrix * mvPosition;
  }
`;

export const cloudLayerFragmentShader = /* glsl */ `
  uniform sampler2D uCloudMap;
  uniform float uOpacity;
  uniform vec3 uTintColor;

  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vViewDir;

  void main() {
    vec4 cloudSample = texture2D(uCloudMap, vUv);
    float density = smoothstep(0.32, 0.94, cloudSample.r);
    float fresnel = pow(1.0 - clamp(dot(normalize(vNormal), normalize(vViewDir)), 0.0, 1.0), 2.5);

    vec3 color = mix(vec3(0.92, 0.96, 1.0), uTintColor, fresnel * 0.45);
    float alpha = density * uOpacity * (0.65 + 0.35 * (1.0 - fresnel));
    gl_FragColor = vec4(color, alpha);
  }
`;

export const rainParticleVertexShader = /* glsl */ `
  uniform float uTime;
  uniform float uPixelRatio;

  attribute float aPhase;
  attribute float aSpeed;
  attribute float aSize;

  varying float vAlpha;

  void main() {
    float progress = fract(aPhase + uTime * aSpeed);
    // Particles drift inward from altitude toward the surface over India's hemisphere
    vec3 dir = normalize(position);
    float baseRadius = length(position);
    float currentRadius = baseRadius - progress * 0.24;
    vec3 displaced = dir * currentRadius;

    vec4 mvPosition = modelViewMatrix * vec4(displaced, 1.0);
    gl_Position = projectionMatrix * mvPosition;
    gl_PointSize = aSize * uPixelRatio * (18.0 / max(1.0, -mvPosition.z));

    // Smooth fade-in and fade-out along fall trajectory
    vAlpha = sin(progress * 3.14159265) * 0.62;
  }
`;

export const rainParticleFragmentShader = /* glsl */ `
  uniform vec3 uColorCyan;
  uniform vec3 uColorEmerald;

  varying float vAlpha;

  void main() {
    vec2 centered = gl_PointCoord - vec2(0.5);
    // Slightly elongated vertical raindrop feel
    float dist = length(vec2(centered.x * 1.45, centered.y));
    if (dist > 0.5) discard;

    float soft = smoothstep(0.5, 0.05, dist);
    vec3 color = mix(uColorCyan, uColorEmerald, centered.y + 0.5);
    gl_FragColor = vec4(color, soft * vAlpha);
  }
`;

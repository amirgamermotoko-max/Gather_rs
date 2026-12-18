/* Nova_system_v7.0 — Interactive Three.js Cosmic 3D Engine (Android Primary + iOS WebView Safe) */
import * as THREE from '/static/vendor/three/three.module.js';
import { RoomEnvironment } from '/static/vendor/three/RoomEnvironment.js';

const PALETTE_LIGHTING = {
  violet: {
    primary: 0xa18aff,
    secondary: 0x5a86ff,
    accent: 0x4fe3e8,
    gold: 0xf6cf77,
    planet: 0x6749c4,
    rim: 0xc196ff,
    bgDark: 0x090d1f,
    bgLight: 0xefeefe,
  },
  ocean: {
    primary: 0x3ec6f8,
    secondary: 0x356df2,
    accent: 0x5ff2dc,
    gold: 0xf5cf72,
    planet: 0x2264b8,
    rim: 0x76ecff,
    bgDark: 0x061121,
    bgLight: 0xeaf4ff,
  },
  emerald: {
    primary: 0x3cd99e,
    secondary: 0x1b9a84,
    accent: 0x6af2e0,
    gold: 0xedd173,
    planet: 0x197861,
    rim: 0x7df5c7,
    bgDark: 0x061513,
    bgLight: 0xeafaf3,
  },
  rose: {
    primary: 0xf57db8,
    secondary: 0x9b6df2,
    accent: 0x78c7ff,
    gold: 0xf7ca86,
    planet: 0x943d89,
    rim: 0xffa6d8,
    bgDark: 0x140a1a,
    bgLight: 0xfdedf6,
  },
  amber: {
    primary: 0xf5ad42,
    secondary: 0xe06d42,
    accent: 0x58d8cf,
    gold: 0xffe082,
    planet: 0x9f5724,
    rim: 0xffce7a,
    bgDark: 0x140e08,
    bgLight: 0xfcf4e6,
  },
};

const PAGE_STAGE = {
  home:        { x: 1.48,  y: 0.42,  z: -0.45, scale: 1.00, rx: 0.14, ry: -0.34, orbit: 1.00 },
  wallet:      { x: 1.32,  y: 0.88,  z: -0.95, scale: 0.92, rx: 0.22, ry: -0.48, orbit: 0.88 },
  marketplace: { x: -1.65, y: 0.65,  z: -1.35, scale: 0.80, rx: 0.10, ry:  0.48, orbit: 0.85 },
  auction:     { x: -1.55, y: 0.78,  z: -1.25, scale: 0.82, rx: 0.18, ry:  0.55, orbit: 0.92 },
  daily:       { x: 1.65,  y: 0.62,  z: -0.95, scale: 0.88, rx: 0.12, ry: -0.42, orbit: 1.25 },
  airdrops:    { x: -1.62, y: 0.66,  z: -0.95, scale: 0.85, rx: 0.16, ry:  0.45, orbit: 1.18 },
  lootbox:     { x: 1.72,  y: 0.75,  z: -1.00, scale: 0.88, rx: 0.20, ry: -0.50, orbit: 1.35 },
  vip:         { x: 1.85,  y: 0.90,  z: -1.75, scale: 0.74, rx: 0.18, ry: -0.45, orbit: 0.65 },
  leaderboard: { x: 1.72,  y: 0.78,  z: -1.40, scale: 0.78, rx: 0.14, ry: -0.36, orbit: 0.82 },
  games:       { x: -1.55, y: 0.58,  z: -0.85, scale: 0.92, rx: 0.24, ry:  0.42, orbit: 1.30 },
  singleGames: { x: -1.55, y: 0.58,  z: -0.85, scale: 0.90, rx: 0.24, ry:  0.42, orbit: 1.28 },
  mines:       { x: 1.80,  y: 0.86,  z: -1.60, scale: 0.76, rx: 0.20, ry: -0.52, orbit: 1.05 },
  plinko:      { x: -1.75, y: 0.86,  z: -1.60, scale: 0.76, rx: 0.20, ry:  0.52, orbit: 1.05 },
  slot:        { x: 1.80,  y: 0.82,  z: -1.45, scale: 0.80, rx: 0.22, ry: -0.48, orbit: 1.15 },
  control:     { x: 1.95,  y: 0.95,  z: -2.00, scale: 0.70, rx: 0.10, ry: -0.40, orbit: 0.60 },
  explore:     { x: 0.0,   y: 0.0,   z: -4.0,  scale: 0.50, rx: 0.0,  ry:  0.0,  orbit: 0.40 },
};

// Module-scope reusable scratch objects (zero per-frame GC allocations)
const _colorA = new THREE.Color();
const _colorB = new THREE.Color();
const _colorC = new THREE.Color();
const _dummy = new THREE.Object3D();
const _raycaster = new THREE.Raycaster();
const _ndc = new THREE.Vector2();

function detectSoftwareWebGL() {
  try {
    const probe = document.createElement('canvas');
    const gl = probe.getContext('webgl2') || probe.getContext('webgl') || probe.getContext('experimental-webgl');
    if (!gl) return { supported: false, software: false };
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const rendererStr = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '') : '';
    const software = /swiftshader|llvmpipe|softpipe|mesa offscreen|microsoft basic render/i.test(rendererStr);
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return { supported: true, software };
  } catch {
    return { supported: false, software: false };
  }
}

function makeBrushedMetalTexture() {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#151935';
  ctx.fillRect(0, 0, 512, 512);

  const cx = 256, cy = 256;
  for (let r = 36; r < 248; r += 3) {
    ctx.strokeStyle = r % 18 === 0 ? 'rgba(182, 168, 255, 0.18)' : 'rgba(255, 255, 255, 0.036)';
    ctx.lineWidth = r % 18 === 0 ? 1.4 : 0.8;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();
  }
  for (let i = 0; i < 72; i++) {
    const ang = (i / 72) * Math.PI * 2;
    const inner = i % 6 === 0 ? 216 : 226;
    const outer = 242;
    ctx.strokeStyle = i % 6 === 0 ? 'rgba(195, 224, 255, 0.36)' : 'rgba(170, 155, 255, 0.16)';
    ctx.lineWidth = i % 6 === 0 ? 2 : 1;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(ang) * inner, cy + Math.sin(ang) * inner);
    ctx.lineTo(cx + Math.cos(ang) * outer, cy + Math.sin(ang) * outer);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

function makeCrateredPlanetTexture() {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext('2d');
  const grad = ctx.createLinearGradient(0, 0, 512, 256);
  grad.addColorStop(0, '#4d3a8a');
  grad.addColorStop(0.5, '#7256b8');
  grad.addColorStop(1, '#31255d');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 256);

  let seed = 42;
  const rnd = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < 65; i++) {
    const x = rnd() * 512;
    const y = 24 + rnd() * 208;
    const r = 4 + rnd() * 24;
    const rg = ctx.createRadialGradient(x - r * 0.2, y - r * 0.2, r * 0.1, x, y, r);
    rg.addColorStop(0, 'rgba(24, 16, 56, 0.56)');
    rg.addColorStop(0.75, 'rgba(130, 108, 214, 0.25)');
    rg.addColorStop(1, 'rgba(255, 255, 255, 0)');
    ctx.fillStyle = rg;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  return tex;
}

function makeGlowSpriteTexture() {
  const c = document.createElement('canvas');
  c.width = 128;
  c.height = 128;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(64, 64, 2, 64, 64, 64);
  g.addColorStop(0, 'rgba(255, 255, 255, 1)');
  g.addColorStop(0.28, 'rgba(194, 174, 255, 0.68)');
  g.addColorStop(0.62, 'rgba(92, 224, 230, 0.20)');
  g.addColorStop(1, 'rgba(0, 0, 0, 0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function buildNovaLightningNGeometry() {
  const shape = new THREE.Shape();
  shape.moveTo(-0.52, -0.56);
  shape.lineTo(-0.27, -0.56);
  shape.lineTo(-0.27, 0.02);
  shape.lineTo(0.16, -0.56);
  shape.lineTo(0.42, -0.56);
  shape.lineTo(0.50, 0.04);
  shape.lineTo(0.34, 0.02);
  shape.lineTo(0.44, 0.54);
  shape.lineTo(0.22, 0.54);
  shape.lineTo(0.18, -0.08);
  shape.lineTo(-0.24, 0.54);
  shape.lineTo(-0.48, 0.54);
  shape.closePath();

  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: 0.068,
    bevelEnabled: true,
    bevelThickness: 0.022,
    bevelSize: 0.018,
    bevelSegments: 2,
    curveSegments: 8,
  });
  geo.center();
  return geo;
}

function buildFourPointStarGeometry(outer = 0.25, inner = 0.056) {
  const shape = new THREE.Shape();
  for (let i = 0; i < 8; i++) {
    const rad = i % 2 === 0 ? outer : inner;
    const ang = (i * Math.PI) / 4 - Math.PI / 2;
    const px = Math.cos(ang) * rad;
    const py = Math.sin(ang) * rad;
    if (i === 0) shape.moveTo(px, py);
    else shape.lineTo(px, py);
  }
  shape.closePath();
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: 0.045,
    bevelEnabled: true,
    bevelThickness: 0.015,
    bevelSize: 0.012,
    bevelSegments: 1,
  });
  geo.center();
  return geo;
}

function createNovaCoinAssembly(textures, materials) {
  const coinGroup = new THREE.Group();
  coinGroup.name = 'NovaHeroCoin';

  const rimProfile = [
    new THREE.Vector2(0.00, -0.145),
    new THREE.Vector2(1.06, -0.145),
    new THREE.Vector2(1.14, -0.195),
    new THREE.Vector2(1.30, -0.195),
    new THREE.Vector2(1.38, -0.135),
    new THREE.Vector2(1.38,  0.135),
    new THREE.Vector2(1.30,  0.195),
    new THREE.Vector2(1.14,  0.195),
    new THREE.Vector2(1.06,  0.145),
    new THREE.Vector2(0.00,  0.145),
  ];
  const bodyGeo = new THREE.LatheGeometry(rimProfile, 64);
  bodyGeo.rotateX(Math.PI / 2);
  const bodyMesh = new THREE.Mesh(bodyGeo, materials.coinRim);
  coinGroup.add(bodyMesh);

  const faceGeo = new THREE.CircleGeometry(1.06, 48);
  const frontFace = new THREE.Mesh(faceGeo, materials.coinFace);
  frontFace.position.z = 0.149;
  coinGroup.add(frontFace);

  const backFace = new THREE.Mesh(faceGeo, materials.coinFace);
  backFace.rotation.y = Math.PI;
  backFace.position.z = -0.149;
  coinGroup.add(backFace);

  const collarGeo = new THREE.TorusGeometry(1.22, 0.028, 12, 64);
  const frontCollar = new THREE.Mesh(collarGeo, materials.emblemSilver);
  frontCollar.position.z = 0.186;
  coinGroup.add(frontCollar);

  const backCollar = new THREE.Mesh(collarGeo, materials.emblemSilver);
  backCollar.position.z = -0.186;
  coinGroup.add(backCollar);

  const nGeo = buildNovaLightningNGeometry();
  const starGeo = buildFourPointStarGeometry(0.24, 0.055);

  const nFront = new THREE.Mesh(nGeo, materials.emblemSilver);
  nFront.position.set(-0.04, 0.0, 0.185);
  coinGroup.add(nFront);

  const nBack = new THREE.Mesh(nGeo, materials.emblemSilver);
  nBack.rotation.y = Math.PI;
  nBack.position.set(0.04, 0.0, -0.185);
  coinGroup.add(nBack);

  const starFront = new THREE.Mesh(starGeo, materials.starCore);
  starFront.position.set(0.36, 0.18, 0.215);
  coinGroup.add(starFront);

  const starBack = new THREE.Mesh(starGeo, materials.starCore);
  starBack.rotation.y = Math.PI;
  starBack.position.set(-0.36, 0.18, -0.215);
  coinGroup.add(starBack);

  const haloMat = new THREE.SpriteMaterial({
    map: textures.glow,
    color: 0xd9c2ff,
    transparent: true,
    opacity: 0.78,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const starHalo = new THREE.Sprite(haloMat);
  starHalo.scale.set(0.96, 0.96, 1);
  starHalo.position.set(0.36, 0.18, 0.25);
  coinGroup.add(starHalo);

  // Triple nested swirling orbital rings + pulsing shockwave ring
  const ringGroup = new THREE.Group();
  const orbitRingA = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.030, 12, 84), materials.energyRingA);
  orbitRingA.rotation.x = Math.PI * 0.36;
  orbitRingA.rotation.y = -0.22;
  ringGroup.add(orbitRingA);

  const orbitRingB = new THREE.Mesh(new THREE.TorusGeometry(2.38, 0.018, 10, 84), materials.energyRingB);
  orbitRingB.rotation.x = -Math.PI * 0.32;
  orbitRingB.rotation.y = 0.28;
  ringGroup.add(orbitRingB);

  const outerHaloRing = new THREE.Mesh(new THREE.TorusGeometry(2.72, 0.009, 8, 96), materials.energyRingA);
  outerHaloRing.rotation.x = Math.PI * 0.44;
  ringGroup.add(outerHaloRing);

  const pulseWaveMesh = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.025, 10, 64), materials.pulseWave);
  pulseWaveMesh.visible = false;
  ringGroup.add(pulseWaveMesh);

  coinGroup.add(ringGroup);

  return {
    coinGroup,
    bodyMesh,
    ringGroup,
    orbitRingA,
    orbitRingB,
    outerHaloRing,
    pulseWaveMesh,
    starFront,
    starBack,
    starHalo,
  };
}

export function initNova3D() {
  const canvas = document.getElementById('novaSpaceCanvas');
  if (!canvas) return null;

  const glProbe = detectSoftwareWebGL();
  if (!glProbe.supported) return null;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: !glProbe.software,
      powerPreference: 'high-performance',
      stencil: false,
    });
  } catch {
    return null;
  }

  const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '');
  const dprCap = glProbe.software ? 1 : (isMobile ? 1.5 : 2.0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.18;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, window.innerWidth / Math.max(1, window.innerHeight), 0.1, 70);
  camera.position.set(0, 0, 8.2);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;

  const hemiLight = new THREE.HemisphereLight(0xd9d2ff, 0x161a36, 0.9);
  scene.add(hemiLight);

  const keyLight = new THREE.DirectionalLight(0xffffff, 2.3);
  keyLight.position.set(4.5, 5.2, 5.5);
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(0x5ce0e6, 2.0);
  rimLight.position.set(-5.5, -2.5, -2.5);
  scene.add(rimLight);

  const textures = {
    metal: makeBrushedMetalTexture(),
    planet: makeCrateredPlanetTexture(),
    glow: makeGlowSpriteTexture(),
  };

  const materials = {
    coinRim: new THREE.MeshStandardMaterial({ color: 0xb7a8ff, metalness: 0.91, roughness: 0.22 }),
    coinFace: new THREE.MeshStandardMaterial({ map: textures.metal, color: 0x20254b, metalness: 0.72, roughness: 0.32 }),
    emblemSilver: new THREE.MeshStandardMaterial({ color: 0xeae5ff, emissive: 0x452fa0, emissiveIntensity: 0.38, metalness: 0.92, roughness: 0.15 }),
    starCore: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xc299ff, emissiveIntensity: 1.95, metalness: 0.4, roughness: 0.14 }),
    energyRingA: new THREE.MeshStandardMaterial({ color: 0x9d8aff, emissive: 0x9d8aff, emissiveIntensity: 1.45, transparent: true, opacity: 0.74, roughness: 0.22 }),
    energyRingB: new THREE.MeshStandardMaterial({ color: 0x5ce0e6, emissive: 0x5ce0e6, emissiveIntensity: 1.4, transparent: true, opacity: 0.64, roughness: 0.22 }),
    pulseWave: new THREE.MeshBasicMaterial({ color: 0x5ce0e6, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false }),
    planet: new THREE.MeshStandardMaterial({ map: textures.planet, color: 0x765ad6, roughness: 0.82, metalness: 0.1 }),
    planetGlow: new THREE.SpriteMaterial({ map: textures.glow, color: 0x9d8aff, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false }),
    miniCoin: new THREE.MeshStandardMaterial({ color: 0x9d8aff, emissive: 0x2b1d66, emissiveIntensity: 0.34, metalness: 0.86, roughness: 0.24 }),
    sparkOrb: new THREE.MeshStandardMaterial({ color: 0x5ce0e6, emissive: 0x5ce0e6, emissiveIntensity: 1.5, roughness: 0.18 }),
  };

  const cosmicStage = new THREE.Group();
  scene.add(cosmicStage);

  const heroRig = createNovaCoinAssembly(textures, materials);
  cosmicStage.add(heroRig.coinGroup);

  // Cratered Moon / Planetoid + ambient atmosphere halo
  const planet = new THREE.Mesh(
    new THREE.SphereGeometry(1.68, glProbe.software ? 20 : 36, glProbe.software ? 16 : 28),
    materials.planet
  );
  planet.position.set(2.85, 2.15, -4.6);
  const planetHalo = new THREE.Sprite(materials.planetGlow);
  planetHalo.scale.set(5.4, 5.4, 1);
  planet.add(planetHalo);
  cosmicStage.add(planet);

  // Orbiting miniature Nova coins
  const MINI_COUNT = glProbe.software ? 4 : 8;
  const miniGeo = new THREE.CylinderGeometry(0.22, 0.22, 0.052, 24);
  miniGeo.rotateX(Math.PI / 2);
  const miniCoins = new THREE.InstancedMesh(miniGeo, materials.miniCoin, MINI_COUNT);
  const miniSeeds = Array.from({ length: MINI_COUNT }, (_, idx) => ({
    radius: 2.45 + (idx % 4) * 0.56,
    speed: (0.24 + idx * 0.055) * (idx % 2 === 0 ? 1 : -1),
    phase: (idx / MINI_COUNT) * Math.PI * 2,
    tiltY: ((idx % 3) - 1) * 0.44,
    scale: 0.66 + (idx % 3) * 0.20,
  }));
  cosmicStage.add(miniCoins);

  // Interactive luminous energy spark orbs orbiting smoothly around hero stage
  const ORB_COUNT = glProbe.software ? 6 : 14;
  const orbGeo = new THREE.OctahedronGeometry(0.065, 0);
  const sparkOrbs = new THREE.InstancedMesh(orbGeo, materials.sparkOrb, ORB_COUNT);
  const orbSeeds = Array.from({ length: ORB_COUNT }, (_, idx) => ({
    radius: 1.9 + (idx % 5) * 0.62,
    speed: (0.38 + (idx % 4) * 0.14) * (idx % 2 === 0 ? 1 : -1),
    phase: (idx / ORB_COUNT) * Math.PI * 2,
    yAmp: 0.45 + (idx % 3) * 0.35,
  }));
  cosmicStage.add(sparkOrbs);

  // Volumetric Nebula Dust Clouds + Deep Parallax Starfield
  const STAR_COUNT = glProbe.software ? 150 : (isMobile ? 420 : 620);
  const starPositions = new Float32Array(STAR_COUNT * 3);
  const starColors = new Float32Array(STAR_COUNT * 3);
  let seed = 1337;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
  for (let i = 0; i < STAR_COUNT; i++) {
    starPositions[i * 3] = (rand() - 0.5) * 20;
    starPositions[i * 3 + 1] = (rand() - 0.5) * 24;
    starPositions[i * 3 + 2] = -1.2 - rand() * 16;
    const tone = i % 4;
    if (tone === 0) {
      starColors[i * 3] = 1; starColors[i * 3 + 1] = 1; starColors[i * 3 + 2] = 1;
    } else if (tone === 1) {
      starColors[i * 3] = 0.64; starColors[i * 3 + 1] = 0.56; starColors[i * 3 + 2] = 1;
    } else if (tone === 2) {
      starColors[i * 3] = 0.32; starColors[i * 3 + 1] = 0.90; starColors[i * 3 + 2] = 0.92;
    } else {
      starColors[i * 3] = 0.96; starColors[i * 3 + 1] = 0.82; starColors[i * 3 + 2] = 0.48;
    }
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
  starGeo.setAttribute('color', new THREE.BufferAttribute(starColors, 3));
  const starMat = new THREE.PointsMaterial({
    size: 0.095,
    map: textures.glow,
    vertexColors: true,
    transparent: true,
    opacity: 0.90,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const starField = new THREE.Points(starGeo, starMat);
  scene.add(starField);

  // Foreground Nebula Dust Clouds (large translucent glowing dust puffs for depth)
  const NEBULA_COUNT = glProbe.software ? 10 : 22;
  const nebPositions = new Float32Array(NEBULA_COUNT * 3);
  const nebColors = new Float32Array(NEBULA_COUNT * 3);
  for (let i = 0; i < NEBULA_COUNT; i++) {
    nebPositions[i * 3] = (rand() - 0.5) * 14;
    nebPositions[i * 3 + 1] = (rand() - 0.5) * 14;
    nebPositions[i * 3 + 2] = -3.0 - rand() * 8;
    const alt = i % 2 === 0;
    nebColors[i * 3] = alt ? 0.62 : 0.32;
    nebColors[i * 3 + 1] = alt ? 0.54 : 0.86;
    nebColors[i * 3 + 2] = 1.0;
  }
  const nebGeo = new THREE.BufferGeometry();
  nebGeo.setAttribute('position', new THREE.BufferAttribute(nebPositions, 3));
  nebGeo.setAttribute('color', new THREE.BufferAttribute(nebColors, 3));
  const nebMat = new THREE.PointsMaterial({
    size: 2.1,
    map: textures.glow,
    vertexColors: true,
    transparent: true,
    opacity: 0.14,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const nebulaCloud = new THREE.Points(nebGeo, nebMat);
  scene.add(nebulaCloud);

  const runtime = {
    palette: 'violet',
    theme: 'dark',
    page: 'home',
    paused: false,
    scrollY: window.scrollY || 0,
    scrollSmooth: window.scrollY || 0,
    ptrX: 0,
    ptrY: 0,
    ptrSmoothX: 0,
    ptrSmoothY: 0,
    touchVelX: 0,
    touchVelY: 0,
    boostEnergy: 0,
    waveProgress: -1,
    reducedMotion: Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches),
    contextLost: false,
    rafId: null,
    disposed: false,
  };

  function applyThemePalette(immediate = false) {
    const pal = PALETTE_LIGHTING[runtime.palette] || PALETTE_LIGHTING.violet;
    const isLight = runtime.theme === 'light';

    _colorA.setHex(pal.primary);
    _colorB.setHex(pal.accent);
    _colorC.setHex(pal.planet);

    materials.coinRim.color.copy(_colorA).lerp(new THREE.Color(0xffffff), isLight ? 0.35 : 0.25);
    materials.energyRingA.color.copy(_colorA);
    materials.energyRingA.emissive.copy(_colorA);
    materials.energyRingB.color.copy(_colorB);
    materials.energyRingB.emissive.copy(_colorB);
    materials.pulseWave.color.copy(_colorB);
    materials.planet.color.copy(_colorC);
    materials.planetGlow.color.copy(_colorA);
    materials.miniCoin.color.copy(_colorA);
    materials.sparkOrb.color.copy(_colorB);
    materials.sparkOrb.emissive.copy(_colorB);
    materials.starCore.emissive.copy(_colorA);
    rimLight.color.copy(_colorB);

    materials.energyRingA.opacity = isLight ? 0.44 : 0.74;
    materials.energyRingB.opacity = isLight ? 0.38 : 0.64;
    materials.planetGlow.opacity = isLight ? 0.16 : 0.34;
    starMat.opacity = isLight ? 0.26 : 0.90;
    starMat.blending = isLight ? THREE.NormalBlending : THREE.AdditiveBlending;
    nebMat.opacity = isLight ? 0.05 : 0.14;
    nebMat.blending = isLight ? THREE.NormalBlending : THREE.AdditiveBlending;
    renderer.toneMappingExposure = isLight ? 0.92 : 1.18;

    if (immediate && !runtime.contextLost && !runtime.paused) renderer.render(scene, camera);
  }

  function resize() {
    if (runtime.disposed || runtime.contextLost) return;
    const w = Math.max(1, window.innerWidth);
    const h = Math.max(1, window.innerHeight);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap));
    renderer.setSize(w, h, false);
    if (runtime.reducedMotion && !runtime.paused) renderer.render(scene, camera);
  }

  let lastTime = performance.now();
  function animate(now) {
    if (runtime.disposed || runtime.contextLost || runtime.paused) {
      runtime.rafId = null;
      return;
    }
    const dt = Math.min(0.06, Math.max(0.001, (now - lastTime) * 0.001));
    lastTime = now;
    const t = now * 0.001;

    runtime.scrollSmooth = THREE.MathUtils.damp(runtime.scrollSmooth, runtime.scrollY, 6, dt);
    runtime.ptrSmoothX = THREE.MathUtils.damp(runtime.ptrSmoothX, runtime.ptrX, 5, dt);
    runtime.ptrSmoothY = THREE.MathUtils.damp(runtime.ptrSmoothY, runtime.ptrY, 5, dt);
    runtime.touchVelX = THREE.MathUtils.damp(runtime.touchVelX, 0, 4.2, dt);
    runtime.touchVelY = THREE.MathUtils.damp(runtime.touchVelY, 0, 4.2, dt);
    runtime.boostEnergy = THREE.MathUtils.damp(runtime.boostEnergy, 0, 2.5, dt);

    const cfg = PAGE_STAGE[runtime.page] || PAGE_STAGE.home;
    const narrow = window.innerWidth < 620;
    const mobileScale = narrow ? 0.72 : 1.0;
    const scrollNorm = Math.min(2.5, runtime.scrollSmooth / 480);

    const targetX = cfg.x * (narrow ? 0.64 : 1.0) + runtime.ptrSmoothX * 0.24 + runtime.touchVelX * 0.12;
    const targetY = cfg.y - scrollNorm * 0.42 + Math.sin(t * 0.9) * 0.08 + runtime.ptrSmoothY * 0.18 + runtime.touchVelY * 0.10;
    const targetZ = cfg.z - scrollNorm * 0.35;
    const targetScale = cfg.scale * mobileScale * (1 + runtime.boostEnergy * 0.10);

    const cg = heroRig.coinGroup;
    cg.position.x = THREE.MathUtils.damp(cg.position.x, targetX, 4.5, dt);
    cg.position.y = THREE.MathUtils.damp(cg.position.y, targetY, 4.5, dt);
    cg.position.z = THREE.MathUtils.damp(cg.position.z, targetZ, 4.5, dt);
    const s = THREE.MathUtils.damp(cg.scale.x, targetScale, 5.5, dt);
    cg.scale.setScalar(s);

    const spinRate = 0.28 * cfg.orbit + runtime.boostEnergy * 2.8 + Math.abs(runtime.touchVelX) * 0.9;
    cg.rotation.x = THREE.MathUtils.damp(cg.rotation.x, cfg.rx + scrollNorm * 0.26 - runtime.ptrSmoothY * 0.26, 5, dt);
    cg.rotation.y += dt * spinRate;
    cg.rotation.z = THREE.MathUtils.damp(cg.rotation.z, Math.sin(t * 0.65) * 0.08 + runtime.ptrSmoothX * 0.14, 4, dt);

    heroRig.orbitRingA.rotation.z += dt * (0.58 + runtime.boostEnergy * 2.0);
    heroRig.orbitRingB.rotation.z -= dt * (0.45 + runtime.boostEnergy * 1.6);
    heroRig.outerHaloRing.rotation.z += dt * 0.20;

    // Expanding shockwave pulse animation when triggered by tap / reward / win
    if (runtime.waveProgress >= 0) {
      runtime.waveProgress += dt * 1.65;
      if (runtime.waveProgress >= 1) {
        runtime.waveProgress = -1;
        heroRig.pulseWaveMesh.visible = false;
      } else {
        heroRig.pulseWaveMesh.visible = true;
        const wScale = 1 + runtime.waveProgress * 2.2;
        heroRig.pulseWaveMesh.scale.setScalar(wScale);
        materials.pulseWave.opacity = (1 - runtime.waveProgress) * 0.85;
      }
    }

    const starPulse = 1 + Math.sin(t * 2.8) * 0.12 + runtime.boostEnergy * 0.30;
    heroRig.starFront.scale.setScalar(starPulse);
    heroRig.starBack.scale.setScalar(starPulse);
    heroRig.starHalo.material.opacity = 0.60 + Math.sin(t * 3.1) * 0.20 + runtime.boostEnergy * 0.25;

    planet.rotation.y = t * 0.048 + scrollNorm * 0.2;
    planet.position.y = 2.15 + scrollNorm * 0.28 + runtime.ptrSmoothY * 0.12;
    planet.position.x = 2.85 + runtime.ptrSmoothX * 0.15;

    for (let i = 0; i < MINI_COUNT; i++) {
      const m = miniSeeds[i];
      const ang = t * m.speed + m.phase + scrollNorm * 0.65 + runtime.boostEnergy * 0.4;
      _dummy.position.set(
        cg.position.x + Math.cos(ang) * m.radius * mobileScale,
        cg.position.y + Math.sin(ang * 0.9) * (m.radius * 0.38) + Math.sin(t + i) * 0.14,
        cg.position.z + Math.sin(ang) * (m.radius * 0.58) - 0.6
      );
      _dummy.rotation.set(t * 0.9 + i, ang + m.tiltY, m.tiltY);
      _dummy.scale.setScalar(m.scale * mobileScale);
      _dummy.updateMatrix();
      miniCoins.setMatrixAt(i, _dummy.matrix);
    }
    miniCoins.instanceMatrix.needsUpdate = true;

    for (let i = 0; i < ORB_COUNT; i++) {
      const o = orbSeeds[i];
      const ang = t * o.speed + o.phase + runtime.boostEnergy * 0.6;
      _dummy.position.set(
        cg.position.x + Math.cos(ang) * o.radius * mobileScale,
        cg.position.y + Math.sin(ang * 1.4 + i) * o.yAmp * mobileScale,
        cg.position.z + Math.sin(ang) * (o.radius * 0.65)
      );
      _dummy.rotation.set(t * 1.6, ang, t * 0.8);
      _dummy.scale.setScalar((0.75 + Math.sin(t * 3 + i) * 0.25) * mobileScale);
      _dummy.updateMatrix();
      sparkOrbs.setMatrixAt(i, _dummy.matrix);
    }
    sparkOrbs.instanceMatrix.needsUpdate = true;

    starField.position.y = (scrollNorm * 1.1) % 4;
    starField.rotation.y = runtime.ptrSmoothX * 0.08 + t * 0.014;
    starField.rotation.x = runtime.ptrSmoothY * 0.05;

    nebulaCloud.rotation.y = -runtime.ptrSmoothX * 0.04 + t * 0.008;
    nebulaCloud.position.y = -(scrollNorm * 0.45) % 2;

    renderer.render(scene, camera);

    if (!runtime.reducedMotion && !document.hidden && !runtime.paused) {
      if (glProbe.software) {
        setTimeout(() => {
          if (!runtime.disposed && !document.hidden && !runtime.paused) runtime.rafId = requestAnimationFrame(animate);
        }, 16);
      } else {
        runtime.rafId = requestAnimationFrame(animate);
      }
    } else {
      runtime.rafId = null;
    }
  }

  function startLoop() {
    if (runtime.disposed || runtime.contextLost || runtime.paused || runtime.rafId || document.hidden) return;
    lastTime = performance.now();
    if (runtime.reducedMotion) {
      renderer.render(scene, camera);
      return;
    }
    runtime.rafId = requestAnimationFrame(animate);
  }

  function stopLoop() {
    if (runtime.rafId) {
      cancelAnimationFrame(runtime.rafId);
      runtime.rafId = null;
    }
  }

  function triggerPulse(amount = 1.0) {
    runtime.boostEnergy = Math.min(2.4, runtime.boostEnergy + Number(amount || 1));
    runtime.waveProgress = 0;
  }

  const onScroll = () => {
    runtime.scrollY = window.scrollY || 0;
    if (runtime.reducedMotion && !runtime.contextLost && !runtime.paused) renderer.render(scene, camera);
  };

  let lastTouchX = null;
  let lastTouchY = null;
  const onPointerMove = (e) => {
    const nx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2;
    const ny = -(e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2;
    runtime.ptrX = nx;
    runtime.ptrY = ny;
    if (e.pointerType === 'touch' && lastTouchX != null) {
      runtime.touchVelX = Math.max(-2, Math.min(2, (e.clientX - lastTouchX) * 0.045));
      runtime.touchVelY = Math.max(-2, Math.min(2, -(e.clientY - lastTouchY) * 0.045));
    }
    lastTouchX = e.clientX;
    lastTouchY = e.clientY;
  };

  const onPointerDown = (e) => {
    if (runtime.paused || runtime.contextLost) return;
    lastTouchX = e.clientX;
    lastTouchY = e.clientY;
    runtime.ptrX = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2;
    runtime.ptrY = -(e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2;

    // Interactive raycast: tapping directly on the Nova coin or background triggers tactile spin & shockwave
    _ndc.x = runtime.ptrX;
    _ndc.y = runtime.ptrY;
    _raycaster.setFromCamera(_ndc, camera);
    const hits = _raycaster.intersectObject(heroRig.bodyMesh, false);
    if (hits.length > 0) {
      triggerPulse(1.45);
    } else if (!e.target.closest?.('button, input, select, textarea, a, details')) {
      triggerPulse(0.65);
    }
  };

  const onPointerUp = () => {
    lastTouchX = null;
    lastTouchY = null;
  };

  const onVisibilityChange = () => {
    if (document.hidden) stopLoop();
    else startLoop();
  };
  const onContextLost = (e) => {
    e.preventDefault();
    runtime.contextLost = true;
    stopLoop();
  };
  const onContextRestored = () => {
    runtime.contextLost = false;
    applyThemePalette(true);
    startLoop();
  };

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('pointermove', onPointerMove, { passive: true });
  window.addEventListener('pointerdown', onPointerDown, { passive: true });
  window.addEventListener('pointerup', onPointerUp, { passive: true });
  window.addEventListener('resize', resize, { passive: true });
  document.addEventListener('visibilitychange', onVisibilityChange);
  canvas.addEventListener('webglcontextlost', onContextLost, false);
  canvas.addEventListener('webglcontextrestored', onContextRestored, false);

  resize();
  applyThemePalette(true);
  startLoop();

  return {
    setThemePalette(theme, palette) {
      runtime.theme = theme === 'light' ? 'light' : 'dark';
      runtime.palette = PALETTE_LIGHTING[palette] ? palette : 'violet';
      applyThemePalette(runtime.reducedMotion);
    },
    setPage(page) {
      runtime.page = PAGE_STAGE[page] ? page : 'home';
    },
    setPaused(paused) {
      runtime.paused = Boolean(paused);
      if (runtime.paused) stopLoop();
      else startLoop();
    },
    pulse(amount = 1.0) {
      triggerPulse(amount);
    },
    dispose() {
      runtime.disposed = true;
      stopLoop();
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      canvas.removeEventListener('webglcontextlost', onContextLost);
      canvas.removeEventListener('webglcontextrestored', onContextRestored);
      Object.values(textures).forEach(t => t.dispose());
      Object.values(materials).forEach(m => m.dispose());
      envTex.dispose();
      pmrem.dispose();
      renderer.dispose();
    },
  };
}

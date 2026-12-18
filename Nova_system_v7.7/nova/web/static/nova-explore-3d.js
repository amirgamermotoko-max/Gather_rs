/* Nova_system_v7.7 — Cinematic Audio, True Black Hole Lensing & Living Universe
 * 3 Original Interstellar-inspired Stereo MP3 Loops + Spatial Panning + Analyser Pulse + Auto-Duck
 * True Schwarzschild Ray-Marched Black Hole (pitch-black core + real 4K CubeMap star bending + polar jets + debris)
 * Multi-Layer Convecting Solar Granulation Star + Scene-Wide Warm Rim + Real Shadows + Dynamic Reflections + God Rays
 * Aurora Borealis · Comets · Docking Shuttle · Micro-Satellites · Multi-Layer Nebula Parallax · Volumetric Dust Motes
 * Hyperdrive Warp Transition · ISS Landmark Inspection · Top-3 Player Trophies · 3D Candlestick Ring · Fear & Greed Aura
 * Whale Alert Meteors · Auto-Tour Director · Pilot Free-Drift · HUD-Free Photo Snapshot
 */
import * as THREE from '/static/vendor/three/three.module.js';
import { EffectComposer } from '/static/vendor/three/postprocessing/EffectComposer.js';
import { RenderPass } from '/static/vendor/three/postprocessing/RenderPass.js';
import { UnrealBloomPass } from '/static/vendor/three/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from '/static/vendor/three/postprocessing/ShaderPass.js';
import { OutputPass } from '/static/vendor/three/postprocessing/OutputPass.js';
import { GLTFLoader } from '/static/vendor/three/loaders/GLTFLoader.js';

export const EXPLORE_TRACKS = [
  { id: 0, title: 'Event Horizon Organ', subtitle: 'Solemn D-minor cathedral organ', url: '/static/audio/event_horizon_organ.mp3' },
  { id: 1, title: 'Orbital Piano', subtitle: 'Intimate felt piano in orbit', url: '/static/audio/orbital_piano.mp3' },
  { id: 2, title: 'Time Dilation', subtitle: 'Soft 1Hz pulse & glass sky', url: '/static/audio/time_dilation.mp3' },
];

export const EXPLORE_ASSET_MANIFEST = [
  '/static/vendor/three/three.module.js',
  '/static/vendor/three/postprocessing/Pass.js',
  '/static/vendor/three/postprocessing/MaskPass.js',
  '/static/vendor/three/postprocessing/ShaderPass.js',
  '/static/vendor/three/postprocessing/RenderPass.js',
  '/static/vendor/three/postprocessing/UnrealBloomPass.js',
  '/static/vendor/three/postprocessing/OutputPass.js',
  '/static/vendor/three/postprocessing/EffectComposer.js',
  '/static/vendor/three/shaders/CopyShader.js',
  '/static/vendor/three/shaders/LuminosityHighPassShader.js',
  '/static/vendor/three/shaders/OutputShader.js',
  '/static/vendor/three/utils/BufferGeometryUtils.js',
  '/static/vendor/three/utils/SkeletonUtils.js',
  '/static/vendor/three/loaders/GLTFLoader.js',
  '/static/textures/explore/cubemap/px.jpg',
  '/static/textures/explore/cubemap/nx.jpg',
  '/static/textures/explore/cubemap/py.jpg',
  '/static/textures/explore/cubemap/ny.jpg',
  '/static/textures/explore/cubemap/pz.jpg',
  '/static/textures/explore/cubemap/nz.jpg',
  '/static/textures/explore/v76_earth_day_4k.jpg',
  '/static/textures/explore/v76_earth_night_4k.jpg',
  '/static/textures/explore/v76_earth_clouds_4k.jpg',
  '/static/textures/explore/v76_earth_normal_4k.jpg',
  '/static/textures/explore/v76_earth_rough_4k.jpg',
  '/static/textures/explore/v76_sun_plasma_2k.jpg',
  '/static/textures/explore/v76_galaxy_2k.jpg',
  '/static/textures/explore/v76_moon_albedo_2k.jpg',
  '/static/textures/explore/v76_asteroid_albedo_1536.jpg',
  '/static/textures/explore/v76_asteroid_normal_1536.jpg',
  '/static/models/explore/nova_iss_elevator.glb',
  '/static/models/explore/nova_cruiser.glb',
  '/static/models/explore/nova_holo_deck.glb',
  '/static/models/explore/nova_crypto_coins_v75.glb',
  '/static/models/explore/nova_asteroids.glb',
  '/static/models/explore/nova_cockpit_frame.glb',
  '/static/models/explore/nova_emblem_coin.glb',
  '/static/audio/event_horizon_organ.mp3',
  '/static/audio/orbital_piano.mp3',
  '/static/audio/time_dilation.mp3',
];

const ISS_LANDMARKS = {
  cupola: {
    title: 'Observation Cupola',
    subtitle: '7-Window Panoramic Dome',
    stats: 'Altitude: 408 km · 360° Earth View',
    localPos: new THREE.Vector3(0.0, 0.14, 0.36),
    radius: 0.42,
  },
  solar: {
    title: 'Photovoltaic Solar Wings',
    subtitle: 'Dual-Axis Tracking Arrays',
    stats: 'Output: 240 kW · 8 Wing Segments',
    localPos: new THREE.Vector3(1.55, 0.08, 0.0),
    radius: 0.62,
  },
  truss: {
    title: 'Integrated Main Truss',
    subtitle: 'Structural Thermal Backbone',
    stats: 'Span: 109 m · Ammonia Cooling Loops',
    localPos: new THREE.Vector3(-1.35, 0.05, 0.0),
    radius: 0.56,
  },
  climber: {
    title: 'Space Elevator Climber',
    subtitle: 'Carbon-Nanotube Tether Car',
    stats: 'Speed: 200 km/h · Laser Power Relay',
    localPos: new THREE.Vector3(0.0, -1.25, 0.0),
    radius: 0.52,
  },
  anchor: {
    title: 'Equatorial Anchor Pad',
    subtitle: 'Floating Oceanic Counter-Base',
    stats: 'Tensile Load: 62 GPa · Zero-Drift Lock',
    localPos: new THREE.Vector3(0.0, -2.55, 0.0),
    radius: 0.58,
  },
};

const _vec3 = new THREE.Vector3();
const _vec3b = new THREE.Vector3();
const _vec3c = new THREE.Vector3();
const _ndc = new THREE.Vector2();
const _raycaster = new THREE.Raycaster();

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

/* ── Custom Dark Cosmic PMREM Environment (upgraded fallback before live CubeCamera capture!) ── */
function buildDarkCosmicEnvironment(renderer) {
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x020309);
  const addPanel = (color, intensity, pos, size) => {
    const mat = new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(intensity) });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(size[0], size[1]), mat);
    mesh.position.set(pos[0], pos[1], pos[2]);
    mesh.lookAt(0, 0, 0);
    envScene.add(mesh);
  };
  addPanel(0xffd089, 2.8, [16, 9, -12], [11, 11]);
  addPanel(0x2fa8e0, 1.15, [-18, 4, 8], [20, 7]);
  addPanel(0x7c46dc, 0.95, [12, -3, 14], [22, 8]);
  addPanel(0x182b56, 0.55, [0, 20, 0], [34, 34]);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envRT = pmrem.fromScene(envScene, 0.06);
  pmrem.dispose();
  envScene.traverse((obj) => {
    if (obj.isMesh) { obj.geometry?.dispose?.(); obj.material?.dispose?.(); }
  });
  return envRT.texture;
}

/* ── v7.7 Studio-Quality Stereo Music Player + Spatial Panning + Analyser + Crystal Chimes ── */
function createSpaceAudio({ initialTrack = 0, initialVolume = 0.65, onTrackChange } = {}) {
  let ctx = null;
  let masterGain = null;
  let duckGain = null;
  let panner = null;
  let analyser = null;
  let freqData = null;
  let audioEl = null;
  let mediaSrc = null;
  let enabled = false;
  let trackIdx = Math.max(0, Math.min(EXPLORE_TRACKS.length - 1, Number(initialTrack) || 0));
  let volume = Math.max(0, Math.min(1, Number.isFinite(Number(initialVolume)) ? Number(initialVolume) : 0.65));
  let isDucking = false;
  let switchToken = 0;

  function ensureGraph() {
    if (ctx && audioEl) return true;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return false;
      ctx = new AudioCtx();
      masterGain = ctx.createGain();
      duckGain = ctx.createGain();
      analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.85;
      freqData = new Uint8Array(analyser.frequencyBinCount);

      panner = typeof ctx.createStereoPanner === 'function' ? ctx.createStereoPanner() : null;

      audioEl = new Audio();
      audioEl.loop = true;
      audioEl.preload = 'auto';
      audioEl.crossOrigin = 'anonymous';
      audioEl.src = EXPLORE_TRACKS[trackIdx].url;

      mediaSrc = ctx.createMediaElementSource(audioEl);
      if (panner) {
        mediaSrc.connect(panner);
        panner.connect(duckGain);
      } else {
        mediaSrc.connect(duckGain);
      }
      duckGain.connect(analyser);
      analyser.connect(masterGain);
      masterGain.connect(ctx.destination);

      masterGain.gain.value = 0.0001;
      duckGain.gain.value = 1.0;
      return true;
    } catch {
      return false;
    }
  }

  function applyMasterGain(rampSec = 0.55) {
    if (!ctx || !masterGain) return;
    const now = ctx.currentTime;
    const target = enabled ? Math.max(0.0001, volume * 0.85) : 0.0001;
    masterGain.gain.cancelScheduledValues(now);
    masterGain.gain.setTargetAtTime(target, now, rampSec);
  }

  async function setEnabled(next) {
    enabled = Boolean(next);
    if (enabled) {
      if (!ensureGraph()) return false;
      if (ctx.state === 'suspended') await ctx.resume().catch(() => {});
      if (audioEl.src && !audioEl.src.endsWith(EXPLORE_TRACKS[trackIdx].url)) {
        audioEl.src = EXPLORE_TRACKS[trackIdx].url;
      }
      audioEl.play().catch(() => {});
      applyMasterGain(0.5);
    } else if (ctx && masterGain) {
      applyMasterGain(0.28);
      const token = ++switchToken;
      setTimeout(() => {
        if (!enabled && token === switchToken && audioEl) {
          audioEl.pause();
        }
      }, 650);
    }
    return enabled;
  }

  async function selectTrack(idx) {
    const nextIdx = ((Number(idx) || 0) % EXPLORE_TRACKS.length + EXPLORE_TRACKS.length) % EXPLORE_TRACKS.length;
    trackIdx = nextIdx;
    onTrackChange?.(trackIdx, EXPLORE_TRACKS[trackIdx]);
    if (!ensureGraph()) return trackIdx;
    const token = ++switchToken;
    const now = ctx.currentTime;
    if (enabled) {
      masterGain.gain.cancelScheduledValues(now);
      masterGain.gain.setTargetAtTime(0.0001, now, 0.14);
      setTimeout(() => {
        if (token !== switchToken || !audioEl) return;
        audioEl.src = EXPLORE_TRACKS[trackIdx].url;
        audioEl.currentTime = 0;
        if (enabled) {
          audioEl.play().catch(() => {});
          applyMasterGain(0.45);
        }
      }, 320);
    } else {
      audioEl.src = EXPLORE_TRACKS[trackIdx].url;
    }
    return trackIdx;
  }

  function setVolume(v) {
    volume = Math.max(0, Math.min(1, Number(v)));
    if (enabled) applyMasterGain(0.12);
    return volume;
  }

  function setPan(p) {
    if (!panner || !ctx) return;
    const clamped = Math.max(-0.55, Math.min(0.55, p));
    panner.pan.setTargetAtTime(clamped, ctx.currentTime, 0.18);
  }

  function setDuck(active) {
    if (!duckGain || !ctx || isDucking === Boolean(active)) return;
    isDucking = Boolean(active);
    duckGain.gain.cancelScheduledValues(ctx.currentTime);
    duckGain.gain.setTargetAtTime(isDucking ? 0.36 : 1.0, ctx.currentTime, isDucking ? 0.16 : 0.45);
  }

  function getPulse() {
    if (!enabled || !analyser || !freqData || ctx?.state !== 'running') return 0;
    analyser.getByteFrequencyData(freqData);
    let sum = 0;
    const bins = Math.min(8, freqData.length);
    for (let i = 0; i < bins; i++) sum += freqData[i];
    return Math.min(1, (sum / (bins * 255)) * 1.45);
  }

  function playTone(kind = 'tap') {
    if (!enabled || !ctx || ctx.state !== 'running') return;
    try {
      const now = ctx.currentTime;
      if (kind === 'warp') {
        // Silky soft filtered bass swell (zero harsh noise!)
        const osc = ctx.createOscillator();
        const flt = ctx.createBiquadFilter();
        const g = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(118, now);
        osc.frequency.exponentialRampToValueAtTime(54, now + 0.55);
        osc.frequency.exponentialRampToValueAtTime(86, now + 1.05);
        flt.type = 'lowpass';
        flt.frequency.setValueAtTime(280, now);
        flt.frequency.exponentialRampToValueAtTime(620, now + 0.35);
        flt.frequency.exponentialRampToValueAtTime(180, now + 1.05);
        g.gain.setValueAtTime(0.0001, now);
        g.gain.linearRampToValueAtTime(0.22 * volume, now + 0.24);
        g.gain.exponentialRampToValueAtTime(0.0001, now + 1.12);
        osc.connect(flt); flt.connect(g); g.connect(ctx.destination);
        osc.start(now); osc.stop(now + 1.18);
        return;
      }
      if (kind === 'photo') {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(1180, now);
        osc.frequency.exponentialRampToValueAtTime(587, now + 0.09);
        g.gain.setValueAtTime(0.0001, now);
        g.gain.linearRampToValueAtTime(0.09, now + 0.008);
        g.gain.exponentialRampToValueAtTime(0.0001, now + 0.14);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(now); osc.stop(now + 0.16);
        return;
      }
      // Soft crystalline pentatonic harmonic chime (zero buzzing!)
      const chords = {
        tap: [587.33, 880.0],
        coin: [659.25, 987.77, 1318.5],
        landmark: [523.25, 783.99, 1046.5],
        trophy: [587.33, 880.0, 1174.66],
        whale: [440.0, 659.25],
      };
      const freqs = chords[kind] || chords.tap;
      freqs.forEach((f, i) => {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        const t0 = now + i * 0.045;
        osc.type = 'sine';
        osc.frequency.setValueAtTime(f, t0);
        g.gain.setValueAtTime(0.0001, t0);
        g.gain.linearRampToValueAtTime((0.055 - i * 0.01) * Math.max(0.25, volume), t0 + 0.014);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.42);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(t0); osc.stop(t0 + 0.46);
      });
    } catch {}
  }

  return {
    setEnabled,
    selectTrack,
    getTrackIndex: () => trackIdx,
    setVolume,
    getVolume: () => volume,
    setPan,
    setDuck,
    getPulse,
    playTone,
    dispose() {
      switchToken++;
      try { audioEl?.pause?.(); } catch {}
      try { ctx?.close?.(); } catch {}
      audioEl = null;
      mediaSrc = null;
      ctx = null;
      masterGain = null;
      duckGain = null;
      panner = null;
      analyser = null;
    },
  };
}

/* ── Custom Shaders ──────────────────────────────────────────────────────── */

// 1. Crisp Spectral Starfield with Airy Halos
const STAR_VERT = /* glsl */ `
  attribute float aSize;
  attribute float aPhase;
  attribute vec3 aColor;
  varying vec3 vColor;
  varying float vTwinkle;
  uniform float uTime;
  uniform float uPixelRatio;
  void main() {
    vColor = aColor;
    vTwinkle = 0.72 + 0.28 * sin(uTime * (0.9 + fract(aPhase) * 1.9) + aPhase * 6.2831);
    vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = clamp(aSize * uPixelRatio * (16.0 / max(2.0, -mvPos.z)), 1.0, 12.0);
    gl_Position = projectionMatrix * mvPos;
  }
`;

const STAR_FRAG = /* glsl */ `
  precision mediump float;
  varying vec3 vColor;
  varying float vTwinkle;
  void main() {
    vec2 uv = gl_PointCoord - 0.5;
    float d = length(uv) * 2.0;
    if (d > 1.0) discard;
    float core = exp(-d * d * 18.0);
    float halo = exp(-d * 4.5) * 0.20;
    gl_FragColor = vec4(vColor * (0.85 + core * 0.35), clamp((core + halo) * vTwinkle, 0.0, 0.95));
  }
`;

// 2. Photoreal 4K Earth Shader with Ocean Specular Glint + Live UTC Terminator + Dynamic City Lights Boost
const EARTH_VERT = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormalW;
  varying vec3 vPosW;
  void main() {
    vUv = uv;
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vPosW = wp.xyz;
    vNormalW = normalize(mat3(modelMatrix) * normal);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const EARTH_FRAG = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  varying vec3 vNormalW;
  varying vec3 vPosW;
  uniform sampler2D uDayMap;
  uniform sampler2D uNightMap;
  uniform sampler2D uRoughMap;
  uniform sampler2D uNormalMap;
  uniform vec3 uSunDir;
  uniform float uCityBoost;

  void main() {
    vec3 N = normalize(vNormalW);
    vec3 V = normalize(cameraPosition - vPosW);
    vec3 L = normalize(uSunDir);

    vec3 nTex = texture2D(uNormalMap, vUv).rgb * 2.0 - 1.0;
    vec3 up = abs(N.y) < 0.95 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
    vec3 T = normalize(cross(up, N));
    vec3 B = normalize(cross(N, T));
    vec3 Np = normalize(N + (T * nTex.x + B * nTex.y) * 0.26);

    vec3 dayCol = texture2D(uDayMap, vUv).rgb;
    vec3 nightCol = texture2D(uNightMap, vUv).rgb;
    float rough = clamp(texture2D(uRoughMap, vUv).r, 0.14, 0.92);

    float ndl = dot(Np, L);
    float dayMask = smoothstep(-0.14, 0.24, ndl);
    float twilight = exp(-pow((ndl + 0.02) / 0.12, 2.0));

    float diff = max(ndl, 0.0);
    vec3 litDay = dayCol * (0.04 + diff * 1.18);
    // Strong warm golden-amber scattering along the solar terminator
    litDay += vec3(1.0, 0.48, 0.16) * twilight * (0.18 + 0.22 * (1.0 - rough));

    // Specular star glint strictly over smooth oceans
    vec3 H = normalize(L + V);
    float specPow = mix(112.0, 12.0, rough);
    float specStrength = mix(0.82, 0.04, rough);
    float spec = pow(max(dot(Np, H), 0.0), specPow) * specStrength * max(ndl, 0.0);
    vec3 glint = vec3(1.0, 0.88, 0.65) * spec;

    // Live activity-scaled night-side city lights (gentle, never blows bloom)
    float nightMask = smoothstep(0.10, -0.22, ndl);
    vec3 cities = nightCol * nightMask * clamp(0.68 + uCityBoost * 0.48, 0.55, 1.32);

    // Physical Fresnel Rayleigh atmospheric bounce
    float fresnel = pow(clamp(1.0 - max(dot(N, V), 0.0), 0.0, 1.0), 3.2);
    vec3 rimScatter = mix(vec3(0.14, 0.24, 0.55), vec3(0.28, 0.72, 1.0), dayMask) * fresnel * (0.16 + 0.68 * dayMask);

    vec3 finalCol = litDay * mix(0.16, 1.0, dayMask) + glint + cities + rimScatter;
    gl_FragColor = vec4(finalCol, 1.0);
  }
`;

// 3. Realistic Cloud Layer
const CLOUD_FRAG = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  varying vec3 vNormalW;
  varying vec3 vPosW;
  uniform sampler2D uCloudMap;
  uniform vec3 uSunDir;
  void main() {
    float c = texture2D(uCloudMap, vUv).r;
    float alpha = smoothstep(0.14, 0.82, c) * 0.64;
    if (alpha < 0.01) discard;
    vec3 N = normalize(vNormalW);
    vec3 L = normalize(uSunDir);
    float ndl = dot(N, L);
    float lit = smoothstep(-0.18, 0.35, ndl);
    float twi = exp(-pow((ndl + 0.02) / 0.12, 2.0));
    vec3 col = mix(vec3(0.04, 0.07, 0.14), vec3(0.95, 0.96, 1.0), lit);
    col += vec3(1.0, 0.52, 0.20) * twi * 0.28;
    gl_FragColor = vec4(col, alpha);
  }
`;

// 4. Physical Rayleigh Atmosphere Rim Shell
const ATMO_FRAG = /* glsl */ `
  precision highp float;
  varying vec3 vNormalW;
  varying vec3 vPosW;
  uniform vec3 uSunDir;
  void main() {
    vec3 N = normalize(vNormalW);
    vec3 V = normalize(cameraPosition - vPosW);
    vec3 L = normalize(uSunDir);
    float rim = pow(clamp(1.0 - max(dot(N, V), 0.0), 0.0, 1.0), 3.4);
    float sunWrap = smoothstep(-0.35, 0.72, dot(N, L));
    float twi = exp(-pow((dot(N, L) + 0.05) / 0.18, 2.0));
    vec3 dayAtmo = vec3(0.24, 0.74, 1.0);
    vec3 nightAtmo = vec3(0.18, 0.16, 0.52);
    vec3 col = mix(nightAtmo, dayAtmo, sunWrap) + vec3(1.0, 0.50, 0.18) * twi * 0.42;
    float a = rim * (0.12 + 0.62 * sunWrap);
    gl_FragColor = vec4(col * a, clamp(a, 0.0, 0.74));
  }
`;

// 5. Shimmering Polar Aurora Borealis Curtain Shader
const AURORA_VERT = /* glsl */ `
  varying vec2 vUv;
  uniform float uTime;
  void main() {
    vUv = uv;
    vec3 p = position;
    float wave = sin(uv.x * 18.8495 + uTime * 1.1) * 0.09 + cos(uv.x * 31.4159 - uTime * 0.7) * 0.05;
    p.z += wave;
    p.x += wave * 0.35;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  }
`;

const AURORA_FRAG = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  uniform float uTime;
  void main() {
    float band = sin(vUv.x * 37.699 + uTime * 0.9) * 0.5 + 0.5;
    float curtain = sin(vUv.x * 75.398 - uTime * 1.4) * 0.5 + 0.5;
    float vertFade = smoothstep(0.0, 0.25, vUv.y) * pow(1.0 - vUv.y, 1.6);
    float shimmer = 0.45 + 0.55 * mix(band, curtain, 0.45);
    vec3 col = mix(vec3(0.08, 0.96, 0.62), vec3(0.45, 0.26, 1.0), smoothstep(0.28, 0.92, vUv.y));
    float a = vertFade * shimmer * 0.52;
    gl_FragColor = vec4(col * a * 1.15, clamp(a, 0.0, 0.65));
  }
`;

// 6. Multi-Layer Solar Granulation Photosphere + Chromosphere Shader
const STAR_SURFACE_VERT = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormalW;
  varying vec3 vViewDir;
  varying vec3 vLocalPos;
  void main() {
    vUv = uv;
    vLocalPos = normalize(position);
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vNormalW = normalize(mat3(modelMatrix) * normal);
    vViewDir = normalize(cameraPosition - wp.xyz);
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const STAR_SURFACE_FRAG = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  varying vec3 vNormalW;
  varying vec3 vViewDir;
  varying vec3 vLocalPos;
  uniform sampler2D uPlasma;
  uniform float uTime;

  float hash3(vec3 p) {
    return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453123);
  }
  float noise3(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash3(i);
    float n100 = hash3(i + vec3(1,0,0));
    float n010 = hash3(i + vec3(0,1,0));
    float n110 = hash3(i + vec3(1,1,0));
    float n001 = hash3(i + vec3(0,0,1));
    float n101 = hash3(i + vec3(1,0,1));
    float n011 = hash3(i + vec3(0,1,1));
    float n111 = hash3(i + vec3(1,1,1));
    return mix(
      mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
      mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y),
      f.z
    );
  }
  float fbm3(vec3 p) {
    float v = 0.0, a = 0.52;
    for (int i = 0; i < 4; i++) {
      v += a * noise3(p);
      p = p * 2.15 + vec3(0.14 * uTime, -0.09 * uTime, 0.06 * uTime);
      a *= 0.48;
    }
    return v;
  }

  void main() {
    // Seamless 3D boiling solar convection granules + texture blend
    vec3 sp = vLocalPos * 5.2 + vec3(uTime * 0.04, -uTime * 0.025, uTime * 0.03);
    float gran = fbm3(sp);
    float cells = fbm3(vLocalPos * 12.0 - vec3(uTime * 0.08, uTime * 0.05, 0.0));
    vec3 texP = texture2D(uPlasma, vUv + vec2(uTime * 0.008, -uTime * 0.004)).rgb;
    float texLum = dot(texP, vec3(0.3, 0.59, 0.11));

    float heat = clamp(gran * 0.55 + cells * 0.30 + texLum * 0.42, 0.0, 1.0);
    // Occasional darker active sunspot patches for hyper-real scale
    float spot = smoothstep(0.28, 0.42, gran);

    vec3 darkSpot = vec3(0.42, 0.08, 0.01);
    vec3 deepOrange = vec3(0.95, 0.34, 0.04);
    vec3 brightAmber = vec3(1.42, 0.86, 0.28);
    vec3 whiteCore = vec3(1.68, 1.32, 0.78);

    vec3 col = mix(deepOrange, brightAmber, smoothstep(0.22, 0.72, heat));
    col = mix(col, whiteCore, smoothstep(0.72, 0.96, heat));
    col = mix(darkSpot, col, mix(0.42, 1.0, spot));

    float ndv = clamp(dot(normalize(vNormalW), normalize(vViewDir)), 0.0, 1.0);
    float limb = pow(ndv, 0.42);
    float chromo = pow(1.0 - ndv, 2.8);
    col = col * (0.48 + 0.72 * limb) + vec3(1.25, 0.46, 0.10) * chromo * 0.65;
    gl_FragColor = vec4(col, 1.0);
  }
`;

// Soft Atmospheric Corona Halo around the Star
const CORONA_FRAG = /* glsl */ `
  precision highp float;
  varying vec3 vNormalW;
  varying vec3 vViewDir;
  void main() {
    float ndv = clamp(dot(normalize(-vNormalW), normalize(vViewDir)), 0.0, 1.0);
    float glow = pow(ndv, 3.6);
    vec3 col = mix(vec3(0.85, 0.32, 0.05), vec3(1.0, 0.72, 0.30), glow);
    gl_FragColor = vec4(col * glow * 0.72, glow * 0.58);
  }
`;

// Animated Magnetic Solar Prominence / Flare Loops
const FLARE_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;
const FLARE_FRAG = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  uniform float uTime;
  uniform float uSeed;
  void main() {
    float flow = sin(vUv.x * 16.0 - uTime * (1.8 + uSeed) + uSeed * 6.0) * 0.5 + 0.5;
    float archFade = sin(vUv.x * 3.14159);
    float pulse = 0.65 + 0.35 * sin(uTime * 1.4 + uSeed * 9.0);
    vec3 col = mix(vec3(0.95, 0.28, 0.04), vec3(1.32, 0.78, 0.26), flow);
    float a = pow(archFade, 1.4) * (0.28 + 0.52 * flow) * pulse;
    gl_FragColor = vec4(col * a, clamp(a, 0.0, 0.72));
  }
`;

// 7. TRUE Pitch-Black Schwarzschild Ray-Marched Black Hole with REAL 4K CubeMap Star Bending!
const BH_VERT = /* glsl */ `
  varying vec3 vWorldPos;
  void main() {
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    gl_Position = projectionMatrix * viewMatrix * wp;
  }
`;

const BH_FRAG = /* glsl */ `
  precision highp float;
  varying vec3 vWorldPos;
  uniform vec3 uCenter;
  uniform float uRadius;
  uniform float uTime;
  uniform float uSteps;
  uniform samplerCube uSkyMap;
  uniform float uHasSky;
  uniform vec3 uAuraTint;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
  }
  float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(
      mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
      mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
      u.y
    );
  }
  float fbm(vec2 p) {
    float v = 0.0, a = 0.52;
    for (int i = 0; i < 4; i++) {
      v += a * noise(p);
      p = p * 2.12 + vec2(13.7, 5.9);
      a *= 0.48;
    }
    return v;
  }

  void main() {
    vec3 ro = cameraPosition - uCenter;
    vec3 rd = normalize(vWorldPos - cameraPosition);

    float boundR = uRadius * 4.8;
    float b = dot(ro, rd);
    float c = dot(ro, ro) - boundR * boundR;
    float disc = b * b - c;
    if (disc < 0.0) discard;
    float tStart = max(0.0, -b - sqrt(disc));
    vec3 p = ro + rd * tStart;

    // Slight accretion tilt matching Gargantua cinematic framing
    float tilt = 0.22;
    float ct = cos(tilt), st = sin(tilt);

    float rs = uRadius * 0.96;      // Pure pitch-black Schwarzschild event horizon
    float diskIn = rs * 1.48;       // Innermost stable circular orbit (ISCO)
    float diskOut = uRadius * 4.15;

    // Specific angular momentum squared (for exact GR photon geodesic bending term!)
    vec3 hVec = cross(p, rd);
    float h2 = dot(hVec, hVec);

    vec3 diskAccum = vec3(0.0);
    float diskTrans = 1.0;          // 1 = transparent, 0 = opaque
    float captured = 0.0;
    float minDist = 999.0;

    float baseStep = uRadius * mix(0.24, 0.11, clamp((uSteps - 26.0) / 46.0, 0.0, 1.0));

    for (int i = 0; i < 72; i++) {
      if (float(i) >= uSteps) break;
      float r2 = dot(p, p);
      float r = sqrt(r2);
      minDist = min(minDist, r);

      // Event horizon capture: STOP immediately so behind-horizon light NEVER leaks!
      if (r < rs) {
        captured = 1.0;
        break;
      }
      if (r > boundR * 1.12 && i > 6) break;

      // Exact Schwarzschild null geodesic curvature acceleration: -1.5 * rs * h^2 * p / r^5
      float r5 = max(r2 * r2 * r, 0.0001);
      vec3 acc = -p * (1.5 * rs * h2 / r5);
      float ds = baseStep * clamp((r - rs * 0.85) / (uRadius * 1.35), 0.28, 1.9);

      // Midpoint RK2 step for smooth Einstein arcs
      vec3 rdMid = normalize(rd + acc * (0.5 * ds));
      vec3 pMid = p + rdMid * (0.5 * ds);
      float rm2 = dot(pMid, pMid);
      float rm = sqrt(rm2);
      vec3 accMid = -pMid * (1.5 * rs * h2 / max(rm2 * rm2 * rm, 0.0001));
      vec3 rdNext = normalize(rd + accMid * ds);
      vec3 pNext = p + rdMid * ds;

      // Check intersection/proximity with tilted thin accretion disk plane
      vec3 pt = vec3(p.x, p.y * ct - p.z * st, p.y * st + p.z * ct);
      vec3 ptNext = vec3(pNext.x, pNext.y * ct - pNext.z * st, pNext.y * st + pNext.z * ct);
      float rXZ = length(pt.xz);
      float diskH = uRadius * (0.042 + 0.025 * smoothstep(diskIn, diskOut, rXZ));

      bool crossed = (pt.y * ptNext.y <= 0.0);
      if ((abs(pt.y) < diskH * 2.4 || crossed) && rXZ > diskIn && rXZ < diskOut) {
        float ang = atan(pt.z, pt.x);
        float radNorm = clamp((rXZ - diskIn) / (diskOut - diskIn), 0.0, 1.0);
        float kepler = 1.65 / pow(max(rXZ / rs, 1.0), 1.15);
        float swirl = ang + 4.4 / max(0.6, rXZ / uRadius) - uTime * (0.38 + kepler * 0.22);

        float bands = fbm(vec2(radNorm * 11.0 - uTime * 0.14, swirl * 2.6));
        float streaks = fbm(vec2(radNorm * 24.0, swirl * 6.0));
        float vertProf = crossed ? 0.92 : exp(-pow(pt.y / diskH, 2.0) * 1.9);
        float radProf = smoothstep(0.0, 0.12, radNorm) * pow(1.0 - radNorm, 1.45);
        float density = vertProf * radProf * (0.35 + 0.95 * bands) * (0.65 + 0.50 * streaks);

        // Relativistic Doppler beaming (approaching left side brighter golden-white, receding darker amber/aura)
        vec3 tangent = normalize(vec3(-pt.z, 0.0, pt.x));
        float doppler = dot(tangent, -rd);
        float beam = mix(0.32, 1.42, clamp(doppler * 0.5 + 0.5, 0.0, 1.0));

        vec3 innerHot = vec3(1.18, 0.84, 0.44);
        vec3 midAmber = vec3(0.88, 0.36, 0.12);
        vec3 outerTint = mix(vec3(0.32, 0.12, 0.48), uAuraTint, 0.65);
        vec3 dCol = mix(innerHot, midAmber, smoothstep(0.0, 0.42, radNorm));
        dCol = mix(dCol, outerTint, smoothstep(0.36, 0.96, radNorm));

        float absorb = clamp(density * (crossed ? 0.52 : ds * 0.82), 0.0, 0.62);
        diskAccum += diskTrans * dCol * absorb * beam;
        diskTrans *= (1.0 - absorb * 0.88);
        if (diskTrans < 0.03) break;
      }

      p = pNext;
      rd = rdNext;
    }

    // Softly shoulder-compress accretion disk energy so it NEVER blows out white!
    diskAccum = diskAccum / (1.0 + diskAccum * 0.48);

    vec3 bgCol = vec3(0.0);
    float outAlpha = 1.0 - diskTrans;

    if (captured > 0.5) {
      // STRICTLY PURE PITCH-BLACK EVENT HORIZON SHADOW behind any foreground disk strip!
      bgCol = vec3(0.0);
      outAlpha = 1.0;
    } else {
      // ESCAPING RAY: sample the REAL 4K skybox CubeMap along the gravitationally bent direction!
      if (uHasSky > 0.5) {
        vec3 bentSky = textureCube(uSkyMap, normalize(rd)).rgb;
        // Amplify faint star deflection near Einstein ring subtly without haze
        float bendFactor = clamp((rs * 1.9 - minDist) / rs, 0.0, 1.0);
        bgCol = bentSky * (1.0 + bendFactor * 0.55);
        // Only overwrite the outer shell smoothly where bending is noticeable
        outAlpha = max(outAlpha, smoothstep(boundR * 0.98, rs * 1.6, minDist));
      }
      // Razor-thin golden photon ring strictly OUTSIDE the pure black shadow!
      float photonEdge = exp(-pow((minDist - rs * 1.045) / (uRadius * 0.032), 2.0));
      vec3 ringCol = mix(vec3(1.15, 0.78, 0.34), uAuraTint * 1.15, 0.28);
      diskAccum += ringCol * photonEdge * 0.72 * diskTrans;
      outAlpha = max(outAlpha, photonEdge * 0.95);

      // Very subtle outer Fear & Greed Einstein halo
      float aura = exp(-max(0.0, minDist - rs) / (uRadius * 0.65)) * 0.095;
      diskAccum += uAuraTint * aura * diskTrans;
    }

    vec3 finalCol = bgCol * diskTrans + diskAccum;
    if (outAlpha < 0.01) discard;
    gl_FragColor = vec4(finalCol, clamp(outAlpha, 0.0, 1.0));
  }
`;

// 8. Relativistic Black Hole Polar Plasma Jets Shader
const JET_FRAG = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  uniform float uTime;
  uniform vec3 uColor;
  void main() {
    float core = exp(-pow((vUv.x - 0.5) * 4.2, 2.0));
    float heightFade = smoothstep(0.0, 0.14, vUv.y) * pow(1.0 - vUv.y, 2.1);
    float helix = sin(vUv.y * 22.0 - uTime * 3.8 + vUv.x * 6.2831) * 0.5 + 0.5;
    float a = core * heightFade * (0.28 + 0.42 * helix) * 0.45;
    vec3 col = mix(uColor, vec3(0.95, 0.85, 1.0), core * 0.55);
    gl_FragColor = vec4(col * a * 1.35, a);
  }
`;

// 9. Calibrated Soft Volumetric God Ray Pass (20-sample radial solar shafts!)
const GOD_RAY_SHADER = {
  uniforms: {
    tDiffuse: { value: null },
    uLightPos: { value: new THREE.Vector2(0.76, 0.78) },
    uIntensity: { value: 0.14 },
    uTint: { value: new THREE.Color(0xffca8a) },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    precision highp float;
    uniform sampler2D tDiffuse;
    uniform vec2 uLightPos;
    uniform float uIntensity;
    uniform vec3 uTint;
    varying vec2 vUv;
    void main() {
      vec4 base = texture2D(tDiffuse, vUv);
      if (uIntensity <= 0.001) {
        gl_FragColor = base;
        return;
      }
      vec2 delta = (vUv - uLightPos) * (0.52 / 20.0);
      vec2 uv = vUv;
      float illum = 0.0;
      float decay = 0.945;
      float weight = 0.10;
      for (int i = 0; i < 20; i++) {
        uv -= delta;
        vec2 cUv = clamp(uv, 0.0, 1.0);
        vec3 s = texture2D(tDiffuse, cUv).rgb;
        float lum = dot(s, vec3(0.299, 0.587, 0.114));
        float mask = smoothstep(0.55, 1.25, lum);
        illum += mask * weight;
        weight *= decay;
      }
      float dist = length(vUv - uLightPos);
      float env = smoothstep(1.45, 0.08, dist);
      vec3 ray = uTint * illum * env * uIntensity;
      gl_FragColor = vec4(base.rgb + ray, base.a);
    }
  `,
};

/* ── Helper: Build Sleek Docking Shuttle Mesh ── */
function createDockingShuttle() {
  const g = new THREE.Group();
  const hullMat = new THREE.MeshStandardMaterial({ color: 0xdce4f2, roughness: 0.34, metalness: 0.65 });
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x1b2236, roughness: 0.5, metalness: 0.5 });
  const glowMat = new THREE.MeshBasicMaterial({ color: 0x38e4ff });

  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.11, 0.42, 12), hullMat);
  body.rotation.z = Math.PI * 0.5;
  g.add(body);

  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.18, 12), darkMat);
  nose.rotation.z = -Math.PI * 0.5;
  nose.position.x = 0.30;
  g.add(nose);

  const wingGeo = new THREE.BoxGeometry(0.22, 0.015, 0.42);
  const wings = new THREE.Mesh(wingGeo, hullMat);
  wings.position.set(-0.08, -0.02, 0);
  g.add(wings);

  const thruster = new THREE.Mesh(new THREE.SphereGeometry(0.055, 8, 8), glowMat);
  thruster.position.x = -0.24;
  g.add(thruster);

  return { group: g, thruster };
}

/* ── Helper: Build Micro-Satellite Mesh with Blinking Beacon ── */
function createMicroSatellite(colorHex = 0x38e4ff) {
  const g = new THREE.Group();
  const bus = new THREE.Mesh(
    new THREE.BoxGeometry(0.11, 0.11, 0.11),
    new THREE.MeshStandardMaterial({ color: 0xc8a458, roughness: 0.32, metalness: 0.85 })
  );
  g.add(bus);
  const panelMat = new THREE.MeshStandardMaterial({ color: 0x1d4d99, roughness: 0.25, metalness: 0.82 });
  const pL = new THREE.Mesh(new THREE.BoxGeometry(0.01, 0.09, 0.34), panelMat);
  pL.position.z = 0.24;
  const pR = pL.clone();
  pR.position.z = -0.24;
  g.add(pL, pR);
  const beaconMat = new THREE.MeshBasicMaterial({ color: colorHex });
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.032, 8, 8), beaconMat);
  beacon.position.y = 0.085;
  g.add(beacon);
  return { group: g, beaconMat };
}

/* ── Helper: Build Floating 3D Trophy Obelisk for Top-3 Players ── */
function createTrophyObelisk(rank) {
  const colors = [0xffcf5c, 0xd8e2f5, 0xe08d5a];
  const col = colors[rank - 1] || colors[0];
  const g = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ color: col, roughness: 0.18, metalness: 0.92, emissive: col, emissiveIntensity: 0.24 });
  const crystal = new THREE.Mesh(new THREE.OctahedronGeometry(0.24, 0), mat);
  crystal.scale.set(0.85, 1.38, 0.85);
  g.add(crystal);

  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(0.32, 0.022, 10, 28),
    new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.72 })
  );
  ring.rotation.x = Math.PI * 0.42;
  g.add(ring);

  const hit = new THREE.Mesh(new THREE.SphereGeometry(0.46, 10, 8), new THREE.MeshBasicMaterial({ visible: false }));
  hit.userData.trophyRank = rank;
  g.add(hit);
  return { group: g, crystal, ring, hit };
}

export function initNovaExplore3D({
  canvas,
  initialQuality = 'ultra',
  initialTrack = 0,
  initialVolume = 0.65,
  onAnchorsUpdate,
  onSelectTarget,
  onWorldChange,
  onFirstInteract,
  onModeChange,
  onInspectCoin,
  onInspectLandmark,
  onInspectTrophy,
  onQualityChange,
  onTrackChange,
  onCameraModeChange,
}) {
  if (!canvas) return null;
  const glProbe = detectSoftwareWebGL();
  if (!glProbe.supported) return null;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: false,
      antialias: !glProbe.software,
      powerPreference: 'high-performance',
      stencil: false,
    });
  } catch {
    return null;
  }

  const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '');
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.98;
  renderer.shadowMap.enabled = !glProbe.software;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const maxAniso = Math.min(16, renderer.capabilities.getMaxAnisotropy?.() || 4);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x020309);
  const camera = new THREE.PerspectiveCamera(44, 16 / 9, 0.1, 260);
  camera.position.set(0, 0.15, 13.8);

  // Fallback dark cosmic PMREM (upgraded with live CubeCamera reflection probe after assets load!)
  let envTex = buildDarkCosmicEnvironment(renderer);
  scene.environment = envTex;
  scene.environmentIntensity = 0.68;

  // True Hero Star world vector + synced sunlight direction
  const sunWorldPos = new THREE.Vector3(8.8, 4.9, -14.8);
  const sunDir = new THREE.Vector3(0.58, 0.36, 0.72).normalize();

  // Upgraded Star-Synced Warm Sunlight + Shadows + Cool Cosmic Fill
  const keyLight = new THREE.DirectionalLight(0xffdfb0, 2.35);
  keyLight.position.copy(sunWorldPos).normalize().multiplyScalar(24);
  keyLight.castShadow = !glProbe.software;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 2;
  keyLight.shadow.camera.far = 60;
  keyLight.shadow.camera.left = -16;
  keyLight.shadow.camera.right = 16;
  keyLight.shadow.camera.top = 16;
  keyLight.shadow.camera.bottom = -16;
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = 0.024;
  scene.add(keyLight);

  // Warm ambient point light literally radiating from the star's real 3D position onto nearby models!
  const starPointLight = new THREE.PointLight(0xffb866, 2.6, 52, 1.35);
  starPointLight.position.copy(sunWorldPos);
  scene.add(starPointLight);

  const hemiLight = new THREE.HemisphereLight(0x3a6eb8, 0x160a30, 0.44);
  scene.add(hemiLight);

  const cyanRim = new THREE.DirectionalLight(0x38e4ff, 0.72);
  cyanRim.position.set(-14, 5, -4);
  scene.add(cyanRim);

  const violetRim = new THREE.DirectionalLight(0x9058f0, 0.62);
  violetRim.position.set(12, -2, -10);
  scene.add(violetRim);

  // Stereo Music & Spatial Audio controller
  const audio = createSpaceAudio({ initialTrack, initialVolume, onTrackChange });

  // Loaders
  const texLoader = new THREE.TextureLoader();
  const cubeLoader = new THREE.CubeTextureLoader();
  const gltfLoader = new GLTFLoader();
  const loadedTextures = {};
  const loadedModels = {};
  let cubeSkyTex = null;

  function loadTex(key, url, isColor = true) {
    return new Promise((resolve) => {
      texLoader.load(url, (tex) => {
        tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        tex.anisotropy = maxAniso;
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.needsUpdate = true;
        loadedTextures[key] = tex;
        resolve(tex);
      }, undefined, () => resolve(null));
    });
  }

  function loadCubeSky() {
    return new Promise((resolve) => {
      cubeLoader.load([
        '/static/textures/explore/cubemap/px.jpg',
        '/static/textures/explore/cubemap/nx.jpg',
        '/static/textures/explore/cubemap/py.jpg',
        '/static/textures/explore/cubemap/ny.jpg',
        '/static/textures/explore/cubemap/pz.jpg',
        '/static/textures/explore/cubemap/nz.jpg',
      ], (tex) => {
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.needsUpdate = true;
        cubeSkyTex = tex;
        scene.background = tex;
        bhDioramaMat.uniforms.uSkyMap.value = tex;
        bhDioramaMat.uniforms.uHasSky.value = 1.0;
        bhInteriorMat.uniforms.uSkyMap.value = tex;
        bhInteriorMat.uniforms.uHasSky.value = 1.0;
        resolve(tex);
      }, undefined, () => resolve(null));
    });
  }

  function loadGlb(key, url) {
    return new Promise((resolve) => {
      gltfLoader.load(url, (gltf) => {
        loadedModels[key] = gltf.scene;
        resolve(gltf.scene);
      }, undefined, () => resolve(null));
    });
  }

  // Deterministic PRNG
  let rngState = 20260770;
  const rand = () => {
    rngState = (rngState * 16807) % 2147483647;
    return (rngState - 1) / 2147483646;
  };

  // ── Multi-Layer 3D Nebula Parallax Depth Shells ───────────────────────────
  const nebulaShells = [];
  for (let i = 0; i < 2; i++) {
    const r = i === 0 ? 44 : 64;
    const mat = new THREE.MeshBasicMaterial({
      color: i === 0 ? 0x6248c8 : 0x246aa8,
      transparent: true,
      opacity: i === 0 ? 0.11 : 0.08,
      side: THREE.BackSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const shell = new THREE.Mesh(new THREE.SphereGeometry(r, 32, 24), mat);
    shell.rotation.set(i * 0.9, i * 1.4, 0.4);
    scene.add(shell);
    nebulaShells.push({ mesh: shell, mat, spd: i === 0 ? 0.008 : -0.005 });
  }

  // ── Crisp Procedural Spectral Starfield layered over 25MP CubeMap ─────────
  const STAR_COUNT = glProbe.software ? 700 : (isMobile ? 1800 : 3200);
  const sPos = new Float32Array(STAR_COUNT * 3);
  const sSz = new Float32Array(STAR_COUNT);
  const sPh = new Float32Array(STAR_COUNT);
  const sCol = new Float32Array(STAR_COUNT * 3);
  for (let i = 0; i < STAR_COUNT; i++) {
    const theta = rand() * Math.PI * 2;
    const phi = Math.acos(2 * rand() - 1);
    const r = 34 + rand() * 54;
    sPos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    sPos[i * 3 + 1] = r * Math.cos(phi);
    sPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    sSz[i] = 0.9 + Math.pow(rand(), 4.2) * 5.2;
    sPh[i] = rand();
    const k = rand();
    if (k < 0.28) { sCol[i * 3] = 0.72; sCol[i * 3 + 1] = 0.88; sCol[i * 3 + 2] = 1.0; }
    else if (k < 0.56) { sCol[i * 3] = 1.0; sCol[i * 3 + 1] = 0.91; sCol[i * 3 + 2] = 0.74; }
    else if (k < 0.72) { sCol[i * 3] = 0.86; sCol[i * 3 + 1] = 0.74; sCol[i * 3 + 2] = 1.0; }
    else { sCol[i * 3] = 1.0; sCol[i * 3 + 1] = 1.0; sCol[i * 3 + 2] = 1.0; }
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute('position', new THREE.BufferAttribute(sPos, 3));
  starGeo.setAttribute('aSize', new THREE.BufferAttribute(sSz, 1));
  starGeo.setAttribute('aPhase', new THREE.BufferAttribute(sPh, 1));
  starGeo.setAttribute('aColor', new THREE.BufferAttribute(sCol, 3));
  const starMat = new THREE.ShaderMaterial({
    vertexShader: STAR_VERT,
    fragmentShader: STAR_FRAG,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 2) } },
  });
  const starPoints = new THREE.Points(starGeo, starMat);
  scene.add(starPoints);

  // ── Volumetric Dust Motes Catching Starlight Shafts ───────────────────────
  const DUST_COUNT = glProbe.software ? 60 : (isMobile ? 160 : 320);
  const dustPos = new Float32Array(DUST_COUNT * 3);
  const dustSpeed = new Float32Array(DUST_COUNT);
  for (let i = 0; i < DUST_COUNT; i++) {
    dustPos[i * 3] = (rand() - 0.5) * 24;
    dustPos[i * 3 + 1] = (rand() - 0.5) * 14;
    dustPos[i * 3 + 2] = -14 + rand() * 24;
    dustSpeed[i] = 0.1 + rand() * 0.28;
  }
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
  const dustMat = new THREE.PointsMaterial({
    color: 0xffd5a0,
    size: 0.065,
    transparent: true,
    opacity: 0.34,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const dustPoints = new THREE.Points(dustGeo, dustMat);
  scene.add(dustPoints);

  // ── Hyperdrive Warp-Jump Star Streaks (attached to camera!) ───────────────
  const WARP_COUNT = glProbe.software ? 36 : 90;
  const warpGroup = new THREE.Group();
  warpGroup.visible = false;
  const warpLines = [];
  for (let i = 0; i < WARP_COUNT; i++) {
    const ang = (i / WARP_COUNT) * Math.PI * 2 + rand() * 0.25;
    const rad = 1.4 + rand() * 5.8;
    const len = 1.6 + rand() * 3.8;
    const geo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(Math.cos(ang) * rad, Math.sin(ang) * rad, -2),
      new THREE.Vector3(Math.cos(ang) * rad, Math.sin(ang) * rad, -2 - len),
    ]);
    const mat = new THREE.LineBasicMaterial({
      color: i % 3 === 0 ? 0xffd088 : 0x70e5ff,
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
    });
    const line = new THREE.Line(geo, mat);
    warpGroup.add(line);
    warpLines.push({ line, mat, zOff: rand() * 14, spd: 26 + rand() * 22 });
  }
  camera.add(warpGroup);

  // ── Shared Hero Shaders & Materials ───────────────────────────────────────
  const earthMat = new THREE.ShaderMaterial({
    vertexShader: EARTH_VERT,
    fragmentShader: EARTH_FRAG,
    uniforms: {
      uDayMap: { value: null },
      uNightMap: { value: null },
      uRoughMap: { value: null },
      uNormalMap: { value: null },
      uSunDir: { value: sunDir },
      uCityBoost: { value: 0.45 },
    },
  });
  const cloudMat = new THREE.ShaderMaterial({
    vertexShader: EARTH_VERT,
    fragmentShader: CLOUD_FRAG,
    transparent: true,
    depthWrite: false,
    uniforms: { uCloudMap: { value: null }, uSunDir: { value: sunDir } },
  });
  const atmoMat = new THREE.ShaderMaterial({
    vertexShader: EARTH_VERT,
    fragmentShader: ATMO_FRAG,
    transparent: true,
    side: THREE.BackSide,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uSunDir: { value: sunDir } },
  });
  const auroraMat = new THREE.ShaderMaterial({
    vertexShader: AURORA_VERT,
    fragmentShader: AURORA_FRAG,
    transparent: true,
    side: THREE.DoubleSide,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 } },
  });
  const sunSurfaceMat = new THREE.ShaderMaterial({
    vertexShader: STAR_SURFACE_VERT,
    fragmentShader: STAR_SURFACE_FRAG,
    uniforms: { uPlasma: { value: null }, uTime: { value: 0 } },
  });
  const coronaMat = new THREE.ShaderMaterial({
    vertexShader: STAR_SURFACE_VERT,
    fragmentShader: CORONA_FRAG,
    transparent: true,
    side: THREE.BackSide,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const galaxyMat = new THREE.MeshBasicMaterial({
    color: 0xffffff,
    transparent: true,
    opacity: 0.90,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const moonMat = new THREE.MeshStandardMaterial({ color: 0xd0d4e0, roughness: 0.92, metalness: 0.04 });

  // Live Fear & Greed aura tint vector (default neutral cosmic amber-violet)
  const auraColor = new THREE.Color(0x8c56ff);
  const targetAuraColor = new THREE.Color(0x8c56ff);

  const bhDioramaMat = new THREE.ShaderMaterial({
    vertexShader: BH_VERT,
    fragmentShader: BH_FRAG,
    transparent: true,
    depthWrite: false,
    side: THREE.BackSide,
    uniforms: {
      uCenter: { value: new THREE.Vector3(0, -1.35, -0.6) },
      uRadius: { value: 1.18 },
      uTime: { value: 0 },
      uSteps: { value: 72 },
      uSkyMap: { value: null },
      uHasSky: { value: 0.0 },
      uAuraTint: { value: auraColor },
    },
  });
  const bhInteriorMat = new THREE.ShaderMaterial({
    vertexShader: BH_VERT,
    fragmentShader: BH_FRAG,
    transparent: true,
    depthWrite: false,
    side: THREE.BackSide,
    uniforms: {
      uCenter: { value: new THREE.Vector3(0, 0.2, -2.5) },
      uRadius: { value: 1.98 },
      uTime: { value: 0 },
      uSteps: { value: 72 },
      uSkyMap: { value: null },
      uHasSky: { value: 0.0 },
      uAuraTint: { value: auraColor },
    },
  });

  const jetMatTop = new THREE.ShaderMaterial({
    vertexShader: FLARE_VERT,
    fragmentShader: JET_FRAG,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uColor: { value: new THREE.Color(0x5ea6ff) } },
  });

  // ── Helper: Build Convecting Plasma Star + Corona + Prominence Loops ──
  function createHeroStar(radius = 1.65) {
    const group = new THREE.Group();
    const core = new THREE.Mesh(new THREE.SphereGeometry(radius, 64, 48), sunSurfaceMat);
    group.add(core);
    const corona = new THREE.Mesh(new THREE.SphereGeometry(radius * 1.48, 36, 28), coronaMat);
    group.add(corona);

    const flares = [];
    const flareDefs = [
      { ang: 0.35, tilt: 0.4, h: 0.56, w: 0.72, seed: 1.1 },
      { ang: 1.65, tilt: -0.35, h: 0.68, w: 0.80, seed: 2.4 },
      { ang: 3.1, tilt: 0.55, h: 0.46, w: 0.62, seed: 3.8 },
      { ang: 4.4, tilt: -0.42, h: 0.58, w: 0.68, seed: 5.1 },
      { ang: 5.5, tilt: 0.22, h: 0.42, w: 0.56, seed: 6.7 },
    ];
    flareDefs.forEach((f) => {
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(-f.w * 0.5, 0, 0),
        new THREE.Vector3(-f.w * 0.25, f.h, 0.08),
        new THREE.Vector3(f.w * 0.25, f.h * 0.92, -0.06),
        new THREE.Vector3(f.w * 0.5, 0, 0),
      ]);
      const mat = new THREE.ShaderMaterial({
        vertexShader: FLARE_VERT,
        fragmentShader: FLARE_FRAG,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: { uTime: { value: 0 }, uSeed: { value: f.seed } },
      });
      const loop = new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.048 * radius, 8, false), mat);
      loop.position.set(
        Math.cos(f.ang) * Math.cos(f.tilt) * radius * 0.96,
        Math.sin(f.tilt) * radius * 0.96,
        Math.sin(f.ang) * Math.cos(f.tilt) * radius * 0.96
      );
      loop.lookAt(loop.position.clone().multiplyScalar(2));
      loop.rotateX(Math.PI * 0.5);
      group.add(loop);
      flares.push(mat);
    });
    return { group, flares };
  }

  function createAuroraPair(planetRadius) {
    const group = new THREE.Group();
    const north = new THREE.Mesh(new THREE.CylinderGeometry(planetRadius * 0.36, planetRadius * 0.44, planetRadius * 0.22, 48, 4, true), auroraMat);
    north.position.y = planetRadius * 0.94;
    const south = north.clone();
    south.position.y = -planetRadius * 0.94;
    south.rotation.x = Math.PI;
    group.add(north, south);
    return group;
  }

  // ── 1. MAIN LANDSCAPE COCKPIT DIORAMA SCENE ───────────────────────────────
  const dioramaGroup = new THREE.Group();
  scene.add(dioramaGroup);

  const pickTargets = [];
  const coinPickTargets = [];
  const landmarkPickTargets = [];
  const trophyPickTargets = [];

  // Realistic Convecting Hero Star (upper-right sky — casts God Rays & scene-wide warm light!)
  const heroStar = createHeroStar(1.68);
  heroStar.group.position.copy(sunWorldPos);
  dioramaGroup.add(heroStar.group);

  // LEFT HERO: Nova Planet + Polar Auroras + ISS + Space Elevator + Shuttle + Micro-Satellites + Top-3 Trophies
  const planetHero = new THREE.Group();
  planetHero.position.set(-4.85, 1.40, -1.2);
  dioramaGroup.add(planetHero);

  const dEarthMesh = new THREE.Mesh(new THREE.SphereGeometry(2.36, 72, 54), earthMat);
  dEarthMesh.castShadow = true;
  dEarthMesh.receiveShadow = true;
  planetHero.add(dEarthMesh);

  const dCloudsMesh = new THREE.Mesh(new THREE.SphereGeometry(2.405, 64, 48), cloudMat);
  planetHero.add(dCloudsMesh);

  const dAtmoMesh = new THREE.Mesh(new THREE.SphereGeometry(2.58, 48, 36), atmoMat);
  planetHero.add(dAtmoMesh);

  const dAuroras = createAuroraPair(2.36);
  dAuroras.rotation.z = 0.16;
  planetHero.add(dAuroras);

  const dIssAnchor = new THREE.Group();
  dIssAnchor.position.set(1.95, 2.38, 0.72);
  dIssAnchor.rotation.set(0.18, 0.4, -0.68);
  dIssAnchor.scale.setScalar(0.56);
  planetHero.add(dIssAnchor);

  const dMoonMini = new THREE.Mesh(new THREE.SphereGeometry(0.32, 32, 24), moonMat);
  dMoonMini.position.set(3.45, 2.05, -2.8);
  planetHero.add(dMoonMini);

  // Orbiting Micro-Satellites around Nova Planet
  const microSats = [];
  for (let i = 0; i < 4; i++) {
    const sat = createMicroSatellite(i % 2 === 0 ? 0x38e4ff : 0xffaa4c);
    sat.group.scale.setScalar(0.55);
    planetHero.add(sat.group);
    microSats.push({ ...sat, rad: 2.95 + (i % 2) * 0.42, ang: (i / 4) * Math.PI * 2, spd: 0.28 + i * 0.05, tilt: (i - 1.5) * 0.35 });
  }

  // Floating 3D Top-3 Player Trophies orbiting Nova Planet!
  let topPlayersData = [
    { rank: 1, name: 'Nova Owner', value: '12,770 NOVA' },
    { rank: 2, name: 'Astra', value: '9,840 NOVA' },
    { rank: 3, name: 'Vega', value: '7,620 NOVA' },
  ];
  const trophies = [];
  for (let r = 1; r <= 3; r++) {
    const tr = createTrophyObelisk(r);
    tr.group.scale.setScalar(0.56);
    planetHero.add(tr.group);
    trophies.push({ ...tr, rank: r, ang: (r - 1) * ((Math.PI * 2) / 3) });
    trophyPickTargets.push(tr.hit);
  }

  const planetHit = new THREE.Mesh(new THREE.SphereGeometry(3.1, 14, 10), new THREE.MeshBasicMaterial({ visible: false }));
  planetHit.userData.targetId = 'planet';
  planetHero.add(planetHit);
  pickTargets.push(planetHit);

  // RIGHT HERO: Nova Universe Spiral Galaxy + Holographic Ring Deck
  const universeHero = new THREE.Group();
  universeHero.position.set(5.1, 1.32, -1.5);
  dioramaGroup.add(universeHero);

  const dHoloDeckAnchor = new THREE.Group();
  dHoloDeckAnchor.position.set(0, -1.16, 0.25);
  dHoloDeckAnchor.rotation.set(0.16, -0.18, 0.02);
  universeHero.add(dHoloDeckAnchor);

  const dGalaxyPlane = new THREE.Mesh(new THREE.PlaneGeometry(6.8, 6.8), galaxyMat);
  dGalaxyPlane.position.set(0, 0.85, -0.68);
  dGalaxyPlane.rotation.set(-0.98, 0.14, 0.26);
  universeHero.add(dGalaxyPlane);

  const DECK_PART_COUNT = glProbe.software ? 50 : 140;
  const dpPos = new Float32Array(DECK_PART_COUNT * 3);
  const dpSeed = new Float32Array(DECK_PART_COUNT);
  for (let i = 0; i < DECK_PART_COUNT; i++) {
    const a = rand() * Math.PI * 2;
    const rad = 0.5 + rand() * 2.15;
    dpPos[i * 3] = Math.cos(a) * rad;
    dpPos[i * 3 + 1] = -0.95 + rand() * 2.0;
    dpPos[i * 3 + 2] = Math.sin(a) * rad;
    dpSeed[i] = rand();
  }
  const dpGeo = new THREE.BufferGeometry();
  dpGeo.setAttribute('position', new THREE.BufferAttribute(dpPos, 3));
  const dpMat = new THREE.PointsMaterial({ color: 0x62d9ff, size: 0.072, transparent: true, opacity: 0.65, blending: THREE.AdditiveBlending, depthWrite: false });
  universeHero.add(new THREE.Points(dpGeo, dpMat));

  const universeHit = new THREE.Mesh(new THREE.SphereGeometry(3.0, 14, 10), new THREE.MeshBasicMaterial({ visible: false }));
  universeHit.userData.targetId = 'universe';
  universeHero.add(universeHit);
  pickTargets.push(universeHit);

  // CENTER-BOTTOM HERO: True Pitch-Black Lensing Black Hole + Polar Jets + Debris Spirals + Coins
  const marketHero = new THREE.Group();
  marketHero.position.set(0.0, -2.05, -0.4);
  dioramaGroup.add(marketHero);

  const dBhShell = new THREE.Mesh(new THREE.SphereGeometry(5.65, 42, 32), bhDioramaMat);
  dBhShell.position.set(0, 0.72, -0.2);
  dBhShell.renderOrder = 2;
  marketHero.add(dBhShell);

  // Twin Relativistic Plasma Jets (north + south poles)
  const dJetGroup = new THREE.Group();
  dJetGroup.position.set(0, 0.72, -0.2);
  dJetGroup.rotation.x = 0.22;
  const jetTopGeo = new THREE.CylinderGeometry(0.42, 0.08, 3.8, 16, 1, true);
  const jetTop = new THREE.Mesh(jetTopGeo, jetMatTop);
  jetTop.position.y = 2.65;
  const jetBot = jetTop.clone();
  jetBot.rotation.x = Math.PI;
  jetBot.position.y = -2.65;
  dJetGroup.add(jetTop, jetBot);
  marketHero.add(dJetGroup);

  // Spiraling Debris Streams pulled inward into Black Hole
  const DEBRIS_COUNT = glProbe.software ? 90 : 280;
  const debPos = new Float32Array(DEBRIS_COUNT * 3);
  const debMeta = [];
  for (let i = 0; i < DEBRIS_COUNT; i++) {
    const rad = 1.65 + rand() * 3.8;
    const ang = rand() * Math.PI * 2;
    debMeta.push({ rad, ang, spd: 0.45 + rand() * 0.75, yOff: (rand() - 0.5) * 0.45, maxR: 5.45 });
  }
  const debGeo = new THREE.BufferGeometry();
  debGeo.setAttribute('position', new THREE.BufferAttribute(debPos, 3));
  const debMat = new THREE.PointsMaterial({ color: 0xffb36c, size: 0.055, transparent: true, opacity: 0.72, blending: THREE.AdditiveBlending, depthWrite: false });
  const dDebrisPts = new THREE.Points(debGeo, debMat);
  dDebrisPts.position.set(0, 0.72, -0.2);
  dDebrisPts.rotation.x = 0.22;
  marketHero.add(dDebrisPts);

  const dCoinsAnchor = new THREE.Group();
  marketHero.add(dCoinsAnchor);

  const dAsteroidsAnchor = new THREE.Group();
  dioramaGroup.add(dAsteroidsAnchor);

  const marketHit = new THREE.Mesh(new THREE.SphereGeometry(2.7, 14, 10), new THREE.MeshBasicMaterial({ visible: false }));
  marketHit.position.set(0, 0.4, 0.2);
  marketHit.userData.targetId = 'market';
  marketHero.add(marketHit);
  pickTargets.push(marketHit);

  // ── Comet Flybys with Bright Coma & Glowing Ion Tails ─────────────────────
  const comets = [];
  for (let i = 0; i < 2; i++) {
    const cg = new THREE.Group();
    const coma = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 10), new THREE.MeshBasicMaterial({ color: 0xdff6ff }));
    const tailGeo = new THREE.ConeGeometry(0.18, 3.6, 10, 1, true);
    tailGeo.rotateZ(Math.PI * 0.5);
    const tailMat = new THREE.MeshBasicMaterial({
      color: i === 0 ? 0x6ce0ff : 0xffe0a8,
      transparent: true,
      opacity: 0.36,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const tail = new THREE.Mesh(tailGeo, tailMat);
    tail.position.x = -1.8;
    cg.add(coma, tail);
    dioramaGroup.add(cg);
    comets.push({ group: cg, tailMat, t: i * 9.5, period: 16 + i * 5, y: 4.8 - i * 1.4, z: -13 - i * 5, dir: i === 0 ? 1 : -1 });
  }

  // ── Dynamic Meteor Shower + Whale Alert Pulse Meteor ──────────────────────
  const METEOR_COUNT = glProbe.software ? 6 : 16;
  const meteors = [];
  const meteorGroup = new THREE.Group();
  dioramaGroup.add(meteorGroup);
  for (let i = 0; i < METEOR_COUNT; i++) {
    const len = 1.6 + rand() * 2.2;
    const geo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(len, len * 0.48, 0)]);
    const mat = new THREE.LineBasicMaterial({ color: i % 3 === 0 ? 0xffc67d : 0x7adfff, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending });
    const line = new THREE.Line(geo, mat);
    meteorGroup.add(line);
    meteors.push({ line, mat, t: rand() * 9.0, period: 4.5 + rand() * 7.0, startX: -12 + rand() * 24, startY: 5.5 + rand() * 5.0, z: -10 - rand() * 14, speed: 9.5 + rand() * 7.5 });
  }

  // Whale Alert bright hyper-meteor
  const whaleGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(5.2, 2.2, 0)]);
  const whaleMat = new THREE.LineBasicMaterial({ color: 0x38ffbe, transparent: true, opacity: 0, blending: THREE.AdditiveBlending });
  const whaleLine = new THREE.Line(whaleGeo, whaleMat);
  meteorGroup.add(whaleLine);
  let whaleTimer = -1;

  const flybys = [];
  const flybyGroup = new THREE.Group();
  dioramaGroup.add(flybyGroup);

  // Camera-anchored sleek cockpit wings
  const cockpitAnchor = new THREE.Group();
  camera.add(cockpitAnchor);
  scene.add(camera);

  // ── 2. THREE BESPOKE HIGH-DETAIL INTERIOR 3D WORLDS ───────────────────────
  // Interior 1: Nova Planet + Auroras + ISS Station + Space Elevator + Shuttle + Landmarks
  const planetWorld = new THREE.Group();
  planetWorld.visible = false;
  scene.add(planetWorld);

  const pwEarthCenter = new THREE.Vector3(-1.0, -9.6, -3.2);
  const pwEarthRadius = 9.4;
  const pwEarth = new THREE.Mesh(new THREE.SphereGeometry(pwEarthRadius, 72, 54), earthMat);
  pwEarth.position.copy(pwEarthCenter);
  pwEarth.receiveShadow = true;
  planetWorld.add(pwEarth);

  const pwClouds = new THREE.Mesh(new THREE.SphereGeometry(pwEarthRadius + 0.14, 64, 48), cloudMat);
  pwClouds.position.copy(pwEarthCenter);
  planetWorld.add(pwClouds);

  const pwAtmo = new THREE.Mesh(new THREE.SphereGeometry(pwEarthRadius + 0.56, 48, 36), atmoMat);
  pwAtmo.position.copy(pwEarthCenter);
  planetWorld.add(pwAtmo);

  const pwAuroras = createAuroraPair(pwEarthRadius);
  pwAuroras.position.copy(pwEarthCenter);
  planetWorld.add(pwAuroras);

  const pwIssPivot = new THREE.Group();
  pwIssPivot.position.set(0.35, 1.85, -1.6);
  pwIssPivot.scale.setScalar(1.42);
  planetWorld.add(pwIssPivot);

  // Interactive Landmark Pick Targets mounted on ISS Station
  Object.entries(ISS_LANDMARKS).forEach(([id, meta]) => {
    const hit = new THREE.Mesh(new THREE.SphereGeometry(meta.radius, 10, 8), new THREE.MeshBasicMaterial({ visible: false }));
    hit.position.copy(meta.localPos);
    hit.userData.landmarkId = id;
    pwIssPivot.add(hit);
    landmarkPickTargets.push(hit);
  });

  // Animated Docking Shuttle approaching ISS station!
  const shuttle = createDockingShuttle();
  shuttle.group.scale.setScalar(0.85);
  pwIssPivot.add(shuttle.group);

  const pwMoon = new THREE.Mesh(new THREE.SphereGeometry(1.1, 36, 28), moonMat);
  pwMoon.position.set(10.5, 4.2, -16.0);
  planetWorld.add(pwMoon);

  const pwStar = createHeroStar(2.45);
  pwStar.group.position.set(18.0, 9.5, -28.0);
  planetWorld.add(pwStar.group);

  // Interior 2: Nova Universe Galaxy Core & Holographic Coin Sanctuary
  const universeWorld = new THREE.Group();
  universeWorld.visible = false;
  scene.add(universeWorld);

  const uwGalaxyBg = new THREE.Mesh(new THREE.PlaneGeometry(24, 24), galaxyMat);
  uwGalaxyBg.position.set(0, 1.2, -11.5);
  universeWorld.add(uwGalaxyBg);

  const uwDeckPivot = new THREE.Group();
  uwDeckPivot.position.set(0, -1.85, -1.0);
  uwDeckPivot.scale.setScalar(1.38);
  universeWorld.add(uwDeckPivot);

  const uwCoinPivot = new THREE.Group();
  uwCoinPivot.position.set(0, 0.72, -0.5);
  universeWorld.add(uwCoinPivot);

  // Interior 3: Market True Lensing Black Hole + Polar Jets + 3D Holographic Candlestick Ring!
  const marketWorld = new THREE.Group();
  marketWorld.visible = false;
  scene.add(marketWorld);

  const mwCenter = new THREE.Vector3(0, 0.2, -2.5);
  const mwBhShell = new THREE.Mesh(new THREE.SphereGeometry(9.5, 48, 36), bhInteriorMat);
  mwBhShell.position.copy(mwCenter);
  mwBhShell.renderOrder = 2;
  marketWorld.add(mwBhShell);

  const mwJetGroup = dJetGroup.clone();
  mwJetGroup.position.copy(mwCenter);
  mwJetGroup.scale.setScalar(1.75);
  marketWorld.add(mwJetGroup);

  const mwCandlesPivot = new THREE.Group();
  mwCandlesPivot.position.copy(mwCenter);
  mwCandlesPivot.rotation.x = 0.22;
  marketWorld.add(mwCandlesPivot);

  const mwCoinsPivot = new THREE.Group();
  mwCoinsPivot.position.copy(mwCenter);
  marketWorld.add(mwCoinsPivot);

  const mwRocksPivot = new THREE.Group();
  mwRocksPivot.position.copy(mwCenter);
  marketWorld.add(mwRocksPivot);

  function updateCandlestickRing(points) {
    while (mwCandlesPivot.children.length) {
      const ch = mwCandlesPivot.children.pop();
      ch.traverse((o) => { if (o.isMesh) { o.geometry?.dispose?.(); o.material?.dispose?.(); } });
    }
    const list = Array.isArray(points) && points.length ? points.slice(-32) : Array.from({ length: 28 }, (_, i) => {
      const p = 100 + Math.sin(i * 0.45) * 8;
      return { open: p - 1.5, close: p + Math.cos(i * 0.7) * 3.5, high: p + 4.5, low: p - 4.0 };
    });
    let minP = Infinity, maxP = -Infinity;
    list.forEach((pt) => {
      const lo = Number(pt.low ?? pt.price ?? pt.close ?? 0);
      const hi = Number(pt.high ?? pt.price ?? pt.close ?? lo);
      if (lo < minP) minP = lo;
      if (hi > maxP) maxP = hi;
    });
    const span = Math.max(1e-6, maxP - minP);
    const ringR = 7.45;
    list.forEach((pt, i) => {
      const op = Number(pt.open ?? pt.price ?? minP);
      const cl = Number(pt.close ?? pt.price ?? op);
      const hi = Number(pt.high ?? Math.max(op, cl));
      const lo = Number(pt.low ?? Math.min(op, cl));
      const isUp = cl >= op;
      const col = isUp ? 0x38e99b : 0xff5e7e;
      const hBody = Math.max(0.08, (Math.abs(cl - op) / span) * 1.9);
      const yMid = ((0.5 * (op + cl) - minP) / span - 0.5) * 1.9;
      const hWick = Math.max(0.16, ((hi - lo) / span) * 2.1);
      const yWick = ((0.5 * (hi + lo) - minP) / span - 0.5) * 1.9;

      const ang = (i / list.length) * Math.PI * 2;
      const grp = new THREE.Group();
      grp.position.set(Math.cos(ang) * ringR, 0.25, Math.sin(ang) * ringR);
      grp.lookAt(0, 0.25, 0);

      const mat = new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.78 });
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.18, hBody, 0.08), mat);
      body.position.y = yMid;
      const wick = new THREE.Mesh(new THREE.BoxGeometry(0.035, hWick, 0.035), mat);
      wick.position.y = yWick;
      grp.add(body, wick);
      mwCandlesPivot.add(grp);
    });
  }
  updateCandlestickRing(null);

  // Runtime refs
  const dCoinsList = [];
  const mwCoinsList = [];
  const dRocksList = [];
  let issOuterRef = null;
  let issInnerRef = null;
  let holoOuterRef = null;
  let holoInnerRef = null;
  let emblemCoinRef = null;
  let cockpitRef = null;

  function calmMaterial(obj, maxEmissive = 0.78) {
    obj.traverse((c) => {
      if (!c.isMesh || !c.material) return;
      const mats = Array.isArray(c.material) ? c.material : [c.material];
      mats.forEach((m) => {
        if (typeof m.emissiveIntensity === 'number' && m.emissiveIntensity > maxEmissive) m.emissiveIntensity = maxEmissive;
        if (m.isMeshStandardMaterial) m.envMapIntensity = 0.85;
      });
    });
  }

  // Real-time CubeCamera Reflection Probe capture (ray-traced-style specular reflections!)
  function captureReflectionProbe() {
    if (glProbe.software || !cubeSkyTex) return;
    try {
      const cubeRT = new THREE.WebGLCubeRenderTarget(256, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
      const cubeCam = new THREE.CubeCamera(0.5, 160, cubeRT);
      cubeCam.position.set(0, 0.6, 1.5);
      const prevVis = [dioramaGroup.visible, planetWorld.visible, universeWorld.visible, marketWorld.visible, cockpitAnchor.visible];
      dioramaGroup.visible = true;
      planetWorld.visible = false;
      universeWorld.visible = false;
      marketWorld.visible = false;
      cockpitAnchor.visible = false;
      cubeCam.update(renderer, scene);
      const pmrem = new THREE.PMREMGenerator(renderer);
      const rt = pmrem.fromCubemap(cubeRT.texture);
      if (envTex) envTex.dispose();
      envTex = rt.texture;
      scene.environment = envTex;
      pmrem.dispose();
      cubeRT.dispose();
      [dioramaGroup.visible, planetWorld.visible, universeWorld.visible, marketWorld.visible, cockpitAnchor.visible] = prevVis;
    } catch {}
  }

  function applyAssetBindings() {
    if (loadedTextures.earthDay) earthMat.uniforms.uDayMap.value = loadedTextures.earthDay;
    if (loadedTextures.earthNight) earthMat.uniforms.uNightMap.value = loadedTextures.earthNight;
    if (loadedTextures.earthRough) earthMat.uniforms.uRoughMap.value = loadedTextures.earthRough;
    if (loadedTextures.earthNormal) earthMat.uniforms.uNormalMap.value = loadedTextures.earthNormal;
    if (loadedTextures.earthClouds) cloudMat.uniforms.uCloudMap.value = loadedTextures.earthClouds;
    if (loadedTextures.sunPlasma) sunSurfaceMat.uniforms.uPlasma.value = loadedTextures.sunPlasma;
    if (loadedTextures.galaxy) {
      galaxyMat.map = loadedTextures.galaxy;
      galaxyMat.needsUpdate = true;
      nebulaShells.forEach((n) => { n.mat.map = loadedTextures.galaxy; n.mat.needsUpdate = true; });
    }
    if (loadedTextures.moon) { moonMat.map = loadedTextures.moon; moonMat.needsUpdate = true; }

    if (loadedModels.iss && !issOuterRef) {
      issOuterRef = loadedModels.iss;
      calmMaterial(issOuterRef, 0.9);
      issOuterRef.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      dIssAnchor.add(issOuterRef);
      issInnerRef = loadedModels.iss.clone();
      pwIssPivot.add(issInnerRef);
    }

    if (loadedModels.cruiser && flybys.length === 0) {
      calmMaterial(loadedModels.cruiser, 0.95);
      for (let i = 0; i < 2; i++) {
        const g = new THREE.Group();
        const ship = loadedModels.cruiser.clone();
        ship.scale.setScalar(i === 0 ? 0.85 : 0.62);
        g.add(ship);
        const trailLen = 3.2;
        const trailMat = new THREE.MeshBasicMaterial({
          color: i === 0 ? 0x38e4ff : 0xffaa4c,
          transparent: true, opacity: 0.50, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false,
        });
        const trail = new THREE.Mesh(new THREE.PlaneGeometry(trailLen, 0.14), trailMat);
        trail.position.set(-trailLen * 0.5 - 0.5, 0, 0);
        g.add(trail);
        flybyGroup.add(g);
        flybys.push({ group: g, trailMat, dir: i === 0 ? 1 : -1, y: i === 0 ? 4.35 : 3.25, z: i === 0 ? -12.5 : -16.8, speed: i === 0 ? 1.45 : 0.95, offset: i * 11.0 });
      }
    }

    if (loadedModels.holoDeck && !holoOuterRef) {
      holoOuterRef = loadedModels.holoDeck;
      calmMaterial(holoOuterRef, 0.85);
      dHoloDeckAnchor.add(holoOuterRef);
      holoInnerRef = loadedModels.holoDeck.clone();
      uwDeckPivot.add(holoInnerRef);
    }

    if (loadedModels.emblem && !emblemCoinRef) {
      emblemCoinRef = loadedModels.emblem;
      calmMaterial(emblemCoinRef, 0.65);
      emblemCoinRef.scale.setScalar(1.05);
      uwCoinPivot.add(emblemCoinRef);
    }

    if (loadedModels.cockpit && !cockpitRef) {
      cockpitRef = loadedModels.cockpit;
      calmMaterial(cockpitRef, 0.68);
      cockpitRef.position.set(0, -0.32, -5.8);
      cockpitAnchor.add(cockpitRef);
    }

    if (loadedModels.coins && dCoinsList.length === 0) {
      calmMaterial(loadedModels.coins, 0.6);
      const dioramaSpecs = [
        { name: 'coin_BTC', sym: 'BTC', x: -3.25, y: 0.72, z: 0.95, s: 0.54, rx: 0.16, ry: 0.42, phase: 0.4 },
        { name: 'coin_BTC', sym: 'BTC', x: -1.85, y: 1.55, z: 1.82, s: 0.72, rx: 0.08, ry: 0.28, phase: 1.2 },
        { name: 'coin_ETH', sym: 'ETH', x: 2.02, y: 1.48, z: 1.65, s: 0.68, rx: 0.10, ry: -0.32, phase: 2.5 },
        { name: 'coin_SOL', sym: 'SOL', x: 2.86, y: 0.35, z: 2.15, s: 0.65, rx: 0.14, ry: -0.38, phase: 3.7 },
        { name: 'coin_NOVA', sym: 'NOVA', x: 4.32, y: -0.68, z: 2.95, s: 0.72, rx: 0.10, ry: -0.46, phase: 4.9 },
      ];
      dioramaSpecs.forEach((sp) => {
        const src = loadedModels.coins.getObjectByName(sp.name);
        if (!src) return;
        const m = src.clone();
        m.position.set(sp.x, sp.y, sp.z);
        m.scale.setScalar(sp.s);
        m.rotation.set(sp.rx, sp.ry, 0);
        dCoinsAnchor.add(m);
        const rec = { mesh: m, sym: sp.sym, baseY: sp.y, baseRy: sp.ry, baseRx: sp.rx, baseS: sp.s, phase: sp.phase, pulse: 0 };
        dCoinsList.push(rec);
        const hit = new THREE.Mesh(new THREE.SphereGeometry(0.75, 10, 8), new THREE.MeshBasicMaterial({ visible: false }));
        hit.userData.coinSym = sp.sym;
        hit.userData.coinRef = rec;
        m.add(hit);
        coinPickTargets.push(hit);
      });

      const orbitSpecs = [
        { name: 'coin_BTC', sym: 'BTC', rad: 5.8, ang: 0.2, spd: 0.24, s: 0.72, yOff: 0.92 },
        { name: 'coin_ETH', sym: 'ETH', rad: 6.2, ang: 1.45, spd: 0.21, s: 0.68, yOff: -0.35 },
        { name: 'coin_SOL', sym: 'SOL', rad: 6.5, ang: 2.75, spd: 0.19, s: 0.66, yOff: 0.45 },
        { name: 'coin_TON', sym: 'TON', rad: 6.0, ang: 3.95, spd: 0.23, s: 0.66, yOff: -0.62 },
        { name: 'coin_NOVA', sym: 'NOVA', rad: 5.5, ang: 5.15, spd: 0.27, s: 0.76, yOff: 0.68 },
      ];
      orbitSpecs.forEach((sp, i) => {
        const src = loadedModels.coins.getObjectByName(sp.name);
        if (!src) return;
        const m = src.clone();
        m.scale.setScalar(sp.s);
        mwCoinsPivot.add(m);
        const rec = { mesh: m, ...sp, idx: i, pulse: 0 };
        mwCoinsList.push(rec);
        const hit = new THREE.Mesh(new THREE.SphereGeometry(0.85, 10, 8), new THREE.MeshBasicMaterial({ visible: false }));
        hit.userData.coinSym = sp.sym;
        hit.userData.coinRef = rec;
        m.add(hit);
        coinPickTargets.push(hit);
      });
    }

    if (loadedModels.asteroids && dRocksList.length === 0) {
      loadedModels.asteroids.traverse((c) => {
        if (!c.isMesh || !c.material) return;
        if (loadedTextures.asteroidAlbedo) c.material.map = loadedTextures.asteroidAlbedo;
        if (loadedTextures.asteroidNormal) c.material.normalMap = loadedTextures.asteroidNormal;
        c.material.roughness = 0.88;
        c.material.metalness = 0.10;
        c.material.envMapIntensity = 0.55;
        c.material.needsUpdate = true;
      });
      const names = ['asteroid_a', 'asteroid_b', 'asteroid_c'];
      const fgLayout = [
        [-6.35, -1.65, 3.6, 0.86], [-1.35, -3.15, 4.4, 0.66], [6.15, -1.35, 3.2, 0.72],
        [-7.65, 2.55, 1.5, 0.36], [-2.8, -2.5, 2.2, 0.28], [1.95, -2.35, 2.6, 0.24],
        [4.55, -2.55, 1.6, 0.34], [-4.25, -2.25, 0.4, 0.22], [-0.55, -2.65, 2.1, 0.18],
        [3.15, -1.85, 0.6, 0.20], [7.4, 1.6, 0.8, 0.26], [-3.45, 0.2, 0.4, 0.16],
      ];
      fgLayout.forEach(([x, y, z, s], idx) => {
        const src = loadedModels.asteroids.getObjectByName(names[idx % 3]);
        if (!src) return;
        const r = src.clone();
        r.position.set(x, y, z);
        r.scale.setScalar(s);
        r.rotation.set(idx * 0.7, idx * 1.1, idx * 0.4);
        dAsteroidsAnchor.add(r);
        dRocksList.push({ mesh: r, baseY: y, spd: 0.12 + (idx % 4) * 0.06, phase: idx * 0.9 });
      });
      for (let i = 0; i < 12; i++) {
        const src = loadedModels.asteroids.getObjectByName(names[i % 3]);
        if (!src) continue;
        const r = src.clone();
        const a = (i / 12) * Math.PI * 2;
        const rad = 8.4 + (i % 3) * 1.4;
        r.position.set(Math.cos(a) * rad, Math.sin(i * 1.7) * 1.8, Math.sin(a) * rad);
        r.scale.setScalar(0.24 + (i % 3) * 0.18);
        mwRocksPivot.add(r);
      }
    }

    captureReflectionProbe();
  }

  // ── 3. Calibrated HDR Post-Processing (Selective Soft Bloom + God Ray Pass) ─
  const composer = glProbe.software ? null : new EffectComposer(renderer);
  let bloomPass = null;
  let godRayPass = null;
  if (composer) {
    composer.addPass(new RenderPass(scene, camera));
    // Calibrated threshold 1.18 prevents whiteouts while giving real solar & photon glint!
    bloomPass = new UnrealBloomPass(new THREE.Vector2(640, 360), 0.18, 0.36, 1.18);
    composer.addPass(bloomPass);
    godRayPass = new ShaderPass(GOD_RAY_SHADER);
    composer.addPass(godRayPass);
    composer.addPass(new OutputPass());
  }

  // ── 4. Camera State Machine (Orbit / Auto-Tour Director / Pilot Free-Drift) ─
  const tourCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, 0.2, 13.8),
    new THREE.Vector3(-4.2, 1.4, 9.8),
    new THREE.Vector3(0.4, -0.4, 8.6),
    new THREE.Vector3(4.6, 1.6, 9.6),
    new THREE.Vector3(2.2, 2.2, 12.8),
  ], true);
  const tourLookCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, -0.1, -0.8),
    new THREE.Vector3(-4.85, 1.35, -1.2),
    new THREE.Vector3(0.0, -1.35, -0.6),
    new THREE.Vector3(5.0, 1.3, -1.5),
    new THREE.Vector3(3.2, 2.4, -8.5),
  ], true);

  const runtime = {
    quality: ['ultra', 'balanced', 'smooth'].includes(initialQuality) ? initialQuality : 'ultra',
    world: 'diorama',
    cameraMode: 'orbit', // 'orbit' | 'tour' | 'pilot'
    tourT: 0,
    wideMode: false,
    panX: 0, panY: 0, panZ: 0,
    targetPanX: 0, targetPanY: 0,
    velX: 0, velY: 0, velZ: 0,
    orbitYaw: 0.25, orbitPitch: 0.18, orbitDist: 8.6,
    targetOrbitYaw: 0.25, targetOrbitPitch: 0.18, targetOrbitDist: 8.6,
    zoomTargetId: null,
    zoomTargetPos: new THREE.Vector3(),
    zoomElapsed: 0,
    zoomDuration: 1.15,
    zoomSwitched: false,
    paused: false,
    disposed: false,
    contextLost: false,
    rafId: null,
    dragging: false,
    dragMoved: 0,
    lastX: 0, lastY: 0,
    interacted: false,
    musicReactive: true,
  };
  const keysPressed = new Set();

  function getQualityProfile(q) {
    if (glProbe.software) return { dpr: 1.0, bhSteps: 28, bloom: false, godRay: 0.0, shadows: false };
    if (q === 'smooth') return { dpr: 1.0, bhSteps: 26, bloom: false, godRay: 0.0, shadows: false };
    if (q === 'balanced') return { dpr: isMobile ? 1.4 : 1.5, bhSteps: 44, bloom: true, godRay: 0.10, shadows: true };
    return { dpr: isMobile ? 1.85 : 2.0, bhSteps: 72, bloom: true, godRay: 0.14, shadows: true };
  }

  function applyQuality(q) {
    const valid = ['ultra', 'balanced', 'smooth'].includes(q) ? q : 'ultra';
    runtime.quality = valid;
    const prof = getQualityProfile(valid);
    bhDioramaMat.uniforms.uSteps.value = prof.bhSteps;
    bhInteriorMat.uniforms.uSteps.value = prof.bhSteps;
    renderer.shadowMap.enabled = prof.shadows && !glProbe.software;
    keyLight.castShadow = renderer.shadowMap.enabled;
    if (bloomPass) bloomPass.enabled = prof.bloom;
    if (godRayPass) godRayPass.enabled = prof.godRay > 0;
    resize();
    onQualityChange?.(valid);
    return valid;
  }

  function setCameraMode(mode) {
    const valid = ['orbit', 'tour', 'pilot'].includes(mode) ? mode : 'orbit';
    runtime.cameraMode = valid;
    if (valid === 'tour' && runtime.world !== 'diorama') returnToSpace();
    if (valid !== 'pilot') { runtime.velX = 0; runtime.velY = 0; runtime.velZ = 0; }
    onCameraModeChange?.(valid);
    return valid;
  }

  function getPanBounds() {
    return runtime.wideMode ? { maxX: 4.8, maxY: 2.35 } : { maxX: 1.75, maxY: 0.96 };
  }

  function clampInteriorCamera(worldId, camPos) {
    if (worldId === 'planet') {
      const dist = camPos.distanceTo(pwEarthCenter);
      const minSafe = pwEarthRadius + 1.05;
      if (dist < minSafe) {
        _vec3b.subVectors(camPos, pwEarthCenter).normalize();
        camPos.copy(pwEarthCenter).addScaledVector(_vec3b, minSafe);
      }
      const issDist = camPos.distanceTo(pwIssPivot.position);
      if (issDist < 2.2) {
        _vec3b.subVectors(camPos, pwIssPivot.position).normalize();
        camPos.copy(pwIssPivot.position).addScaledVector(_vec3b, 2.2);
      }
    } else if (worldId === 'market') {
      const bhDist = camPos.distanceTo(mwCenter);
      if (bhDist < 4.9) {
        _vec3b.subVectors(camPos, mwCenter).normalize();
        camPos.copy(mwCenter).addScaledVector(_vec3b, 4.9);
      }
    } else if (worldId === 'universe') {
      if (camPos.y < -0.55) camPos.y = -0.55;
      const deckDist = camPos.distanceTo(uwCoinPivot.position);
      if (deckDist < 3.2) {
        _vec3b.subVectors(camPos, uwCoinPivot.position).normalize();
        camPos.copy(uwCoinPivot.position).addScaledVector(_vec3b, 3.2);
      }
    }
  }

  function applyWorldVisibility(worldId) {
    runtime.world = worldId;
    dioramaGroup.visible = worldId === 'diorama';
    cockpitAnchor.visible = worldId === 'diorama';
    planetWorld.visible = worldId === 'planet';
    universeWorld.visible = worldId === 'universe';
    marketWorld.visible = worldId === 'market';
    const prof = getQualityProfile(runtime.quality);
    if (bloomPass) bloomPass.strength = worldId === 'market' ? 0.22 : (worldId === 'universe' ? 0.20 : 0.17);
    if (godRayPass) godRayPass.enabled = prof.godRay > 0 && (worldId === 'diorama' || worldId === 'planet');
    onWorldChange?.(worldId);
  }

  function resetInteriorCamera(worldId) {
    if (worldId === 'planet') {
      runtime.targetOrbitYaw = 0.34; runtime.targetOrbitPitch = 0.22; runtime.targetOrbitDist = 7.4;
    } else if (worldId === 'universe') {
      runtime.targetOrbitYaw = 0.18; runtime.targetOrbitPitch = 0.16; runtime.targetOrbitDist = 7.8;
    } else if (worldId === 'market') {
      runtime.targetOrbitYaw = -0.18; runtime.targetOrbitPitch = 0.22; runtime.targetOrbitDist = 12.2;
    }
  }

  function markInteracted() {
    if (!runtime.interacted) { runtime.interacted = true; onFirstInteract?.(); }
    if (runtime.cameraMode === 'tour') setCameraMode('orbit');
  }

  function nudgeView(dx, dy) {
    markInteracted();
    if (runtime.zoomTargetId) return;
    if (runtime.world === 'diorama') {
      if (runtime.cameraMode === 'pilot') {
        runtime.velX += dx * 2.2;
        runtime.velY += dy * 1.4;
      } else {
        const b = getPanBounds();
        runtime.targetPanX = THREE.MathUtils.clamp(runtime.targetPanX + dx * (runtime.wideMode ? 1.55 : 0.72), -b.maxX, b.maxX);
        runtime.targetPanY = THREE.MathUtils.clamp(runtime.targetPanY + dy * (runtime.wideMode ? 0.95 : 0.45), -b.maxY, b.maxY);
      }
    } else {
      runtime.targetOrbitYaw -= dx * 0.34;
      const minPitch = runtime.world === 'planet' ? 0.02 : -0.28;
      runtime.targetOrbitPitch = THREE.MathUtils.clamp(runtime.targetOrbitPitch + dy * 0.24, minPitch, 0.85);
    }
  }

  function toggleWideMode() {
    markInteracted();
    audio.playTone('tap');
    runtime.wideMode = !runtime.wideMode;
    if (!runtime.wideMode) { runtime.targetPanX = 0; runtime.targetPanY = 0; }
    onModeChange?.(runtime.wideMode);
    return runtime.wideMode;
  }

  function focusTarget(id) {
    markInteracted();
    let heroPos = null;
    if (id === 'planet') heroPos = planetHero.position;
    else if (id === 'universe') heroPos = universeHero.position;
    else if (id === 'market') heroPos = marketHero.position;
    if (!heroPos) return;
    audio.setDuck(true);
    audio.playTone('warp');
    if (runtime.world !== 'diorama') applyWorldVisibility('diorama');
    runtime.zoomTargetId = id;
    runtime.zoomTargetPos.copy(heroPos);
    runtime.zoomElapsed = 0;
    runtime.zoomSwitched = false;
    warpGroup.visible = true;
  }

  function returnToSpace() {
    audio.playTone('tap');
    audio.setDuck(false);
    warpGroup.visible = false;
    runtime.zoomTargetId = null;
    runtime.zoomElapsed = 0;
    runtime.zoomSwitched = false;
    runtime.targetPanX = 0;
    runtime.targetPanY = 0;
    runtime.panZ = 0;
    camera.position.set(0, 0.15, 13.8);
    camera.fov = 44;
    camera.updateProjectionMatrix();
    applyWorldVisibility('diorama');
  }

  function resize() {
    if (runtime.disposed || runtime.contextLost) return;
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(1, Math.round(rect.width || window.innerWidth));
    const h = Math.max(1, Math.round(rect.height || window.innerHeight));
    const prof = getQualityProfile(runtime.quality);
    const pr = Math.min(window.devicePixelRatio || 1, prof.dpr);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(pr);
    renderer.setSize(w, h, false);
    if (composer) { composer.setPixelRatio(pr); composer.setSize(w, h); }
    if (bloomPass) bloomPass.resolution.set(w * pr * 0.5, h * pr * 0.5);
    starMat.uniforms.uPixelRatio.value = pr;
  }

  function updateHeroCardAnchors() {
    if (runtime.world !== 'diorama' || runtime.zoomTargetId || runtime.cameraMode === 'tour' || typeof onAnchorsUpdate !== 'function') return;
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(1, rect.width || window.innerWidth);
    const h = Math.max(1, rect.height || window.innerHeight);
    const project = (x, y, z) => {
      _vec3.set(x, y, z).project(camera);
      return { x: (_vec3.x * 0.5 + 0.5) * w, y: (-_vec3.y * 0.5 + 0.5) * h };
    };
    onAnchorsUpdate({
      planet: project(planetHero.position.x + 0.15, planetHero.position.y - 0.12, planetHero.position.z + 2.65),
      universe: project(universeHero.position.x - 0.1, universeHero.position.y + 0.2, universeHero.position.z + 2.2),
      market: project(marketHero.position.x, marketHero.position.y - 0.15, marketHero.position.z + 2.2),
    });
  }

  function updateLiveUtcTerminator() {
    const now = new Date();
    const utcHours = now.getUTCHours() + now.getUTCMinutes() / 60 + now.getUTCSeconds() / 3600;
    const lon = ((utcHours / 24) * Math.PI * 2) - 0.85;
    sunDir.set(Math.sin(lon) * 0.86 + 0.32, 0.34, Math.cos(lon) * 0.42 + 0.55).normalize();
    keyLight.position.copy(sunDir).multiplyScalar(24);
  }

  function triggerWhalePulse(isBullish = true) {
    whaleMat.color.setHex(isBullish ? 0x38ffbe : 0xff708d);
    whaleTimer = 0;
    audio.playTone('whale');
  }

  let lastTime = performance.now();
  function animate(now) {
    if (runtime.disposed || runtime.contextLost || runtime.paused) { runtime.rafId = null; return; }
    const dt = Math.min(0.055, Math.max(0.001, (now - lastTime) * 0.001));
    lastTime = now;
    const t = now * 0.001;

    updateLiveUtcTerminator();

    // Smoothly lerp Black Hole Fear & Greed aura tint
    auraColor.lerp(targetAuraColor, Math.min(1, dt * 1.4));

    // Read music-reactive RMS pulse for holographic rings
    const pulse = runtime.musicReactive ? audio.getPulse() : 0;

    starMat.uniforms.uTime.value = t;
    sunSurfaceMat.uniforms.uTime.value = t;
    auroraMat.uniforms.uTime.value = t;
    jetMatTop.uniforms.uTime.value = t;
    bhDioramaMat.uniforms.uTime.value = t;
    bhInteriorMat.uniforms.uTime.value = t;
    heroStar.flares.forEach((m) => { m.uniforms.uTime.value = t; });
    pwStar.flares.forEach((m) => { m.uniforms.uTime.value = t; });

    // Multi-layer nebula parallax counter-drift
    nebulaShells.forEach((n) => { n.mesh.rotation.y += dt * n.spd; });

    // Gentle volumetric dust motes drift
    const duArr = dustGeo.attributes.position.array;
    for (let i = 0; i < DUST_COUNT; i++) {
      duArr[i * 3 + 1] += Math.sin(t * 0.4 + i) * dt * 0.04;
      duArr[i * 3] -= dt * dustSpeed[i] * 0.14;
      if (duArr[i * 3] < -12) duArr[i * 3] = 12;
    }
    dustGeo.attributes.position.needsUpdate = true;

    // Sync real world centers into ray-marched black hole shaders
    marketHero.localToWorld(_vec3c.set(0, 0.72, -0.2));
    bhDioramaMat.uniforms.uCenter.value.copy(_vec3c);
    bhInteriorMat.uniforms.uCenter.value.copy(mwCenter);

    // Spiral debris pulled inward toward event horizon
    const debArr = debGeo.attributes.position.array;
    for (let i = 0; i < DEBRIS_COUNT; i++) {
      const dm = debMeta[i];
      dm.ang += dt * dm.spd * (2.2 / dm.rad);
      dm.rad -= dt * 0.14;
      if (dm.rad < 1.25) dm.rad = dm.maxR;
      debArr[i * 3] = Math.cos(dm.ang) * dm.rad;
      debArr[i * 3 + 1] = dm.yOff * (dm.rad / dm.maxR);
      debArr[i * 3 + 2] = Math.sin(dm.ang) * dm.rad;
    }
    debGeo.attributes.position.needsUpdate = true;

    // ── Diorama Living Animations ──
    dEarthMesh.rotation.y += dt * 0.025;
    dCloudsMesh.rotation.y += dt * 0.042;
    dMoonMini.position.set(Math.cos(t * 0.12 + 0.6) * 3.85, 1.6 + Math.sin(t * 0.12) * 0.45, Math.sin(t * 0.12 + 0.6) * 3.2 - 1.4);
    dMoonMini.rotation.y += dt * 0.06;

    // Orbiting micro-satellites + blinking nav beacons
    microSats.forEach((sat, i) => {
      const a = sat.ang + t * sat.spd;
      sat.group.position.set(Math.cos(a) * sat.rad, Math.sin(a + sat.tilt) * 1.15, Math.sin(a) * sat.rad);
      sat.group.rotation.y = -a;
      sat.beaconMat.color.setHex((Math.sin(t * 5.0 + i * 2.1) > 0.3) ? (i % 2 === 0 ? 0x38e4ff : 0xff6b6b) : 0x101828);
    });

    // Floating 3D Top-3 Player Trophies orbiting Nova Planet
    trophies.forEach((tr, i) => {
      const a = tr.ang + t * 0.16;
      tr.group.position.set(Math.cos(a) * 3.35, -0.4 + Math.sin(t * 1.2 + i) * 0.22, Math.sin(a) * 2.95 + 0.5);
      tr.crystal.rotation.y += dt * 0.85;
      tr.ring.rotation.z += dt * 0.55;
    });

    // Space Elevator Climber Pod + Docking Shuttle cycle
    const climberY = -1.25 + Math.sin(t * 0.42) * 0.85;
    if (issOuterRef) { const cl = issOuterRef.getObjectByName('elevator_climber'); if (cl) cl.position.y = climberY; }
    if (issInnerRef) { const cl = issInnerRef.getObjectByName('elevator_climber'); if (cl) cl.position.y = climberY; }
    const shCycle = (t * 0.08) % 1;
    const shDist = shCycle < 0.45 ? THREE.MathUtils.lerp(4.6, 0.72, shCycle / 0.45)
      : shCycle < 0.65 ? 0.72
      : THREE.MathUtils.lerp(0.72, 4.6, (shCycle - 0.65) / 0.35);
    shuttle.group.position.set(-shDist, 0.24 + Math.sin(t * 0.6) * 0.05, 0.18);
    shuttle.thruster.visible = shCycle < 0.42 || shCycle > 0.67;

    // Galaxy + Holo Deck + Music-Reactive Ring Glow
    dGalaxyPlane.rotation.z += dt * 0.12;
    dpMat.opacity = 0.52 + pulse * 0.42;
    if (holoOuterRef) {
      const rotor = holoOuterRef.getObjectByName('holo_deck_rotor');
      if (rotor) rotor.rotation.y += dt * (0.34 + pulse * 0.28);
      holoOuterRef.scale.setScalar(1 + pulse * 0.032);
    }

    const dpArr = dpGeo.attributes.position.array;
    for (let i = 0; i < DECK_PART_COUNT; i++) {
      dpArr[i * 3 + 1] += dt * (0.24 + dpSeed[i] * 0.32);
      if (dpArr[i * 3 + 1] > 1.35) dpArr[i * 3 + 1] = -1.05;
    }
    dpGeo.attributes.position.needsUpdate = true;

    for (let i = 0; i < dCoinsList.length; i++) {
      const c = dCoinsList[i];
      c.mesh.position.y = c.baseY + Math.sin(t * 1.05 + c.phase) * 0.13;
      c.mesh.rotation.y = c.baseRy + Math.sin(t * 0.68 + c.phase) * 0.25;
      c.mesh.rotation.x = c.baseRx + Math.cos(t * 0.52 + c.phase) * 0.07;
      if (c.pulse > 0) {
        c.pulse = Math.max(0, c.pulse - dt * 2.2);
        c.mesh.scale.setScalar(c.baseS * (1 + Math.sin(c.pulse * Math.PI) * 0.18));
      }
    }

    for (let i = 0; i < dRocksList.length; i++) {
      const r = dRocksList[i];
      r.mesh.rotation.y += dt * r.spd;
      r.mesh.rotation.x += dt * r.spd * 0.45;
      r.mesh.position.y = r.baseY + Math.sin(t * 0.72 + r.phase) * 0.08;
    }

    for (let i = 0; i < flybys.length; i++) {
      const f = flybys[i];
      const span = 26;
      const x = (((t * f.speed + f.offset) % span) - span * 0.5) * f.dir;
      f.group.position.set(x, f.y + Math.sin(t * 0.4 + i) * 0.25, f.z);
      f.group.rotation.y = f.dir > 0 ? 0 : Math.PI;
      f.trailMat.opacity = 0.34 + 0.18 * Math.sin(t * 8.0 + i * 3.0);
    }

    // Comet Flybys
    comets.forEach((cm) => {
      cm.t += dt;
      const phase = (cm.t % cm.period) / 5.5;
      if (phase < 1.0) {
        cm.group.visible = true;
        const x = THREE.MathUtils.lerp(-18, 18, phase) * cm.dir;
        cm.group.position.set(x, cm.y - phase * 2.4, cm.z);
        cm.group.rotation.y = cm.dir > 0 ? 0 : Math.PI;
        cm.tailMat.opacity = Math.sin(phase * Math.PI) * 0.42;
      } else {
        cm.group.visible = false;
      }
    });

    // Dynamic Meteors + Whale Alert Hyper-Meteor
    for (let i = 0; i < meteors.length; i++) {
      const m = meteors[i];
      m.t += dt;
      const phase = m.t % m.period;
      if (phase < 1.15) {
        const p = phase / 1.15;
        m.line.position.set(m.startX - p * m.speed * 1.15, m.startY - p * m.speed * 0.55, m.z);
        m.mat.opacity = Math.sin(p * Math.PI) * 0.72;
      } else { m.mat.opacity = 0.0; }
    }
    if (whaleTimer >= 0) {
      whaleTimer += dt;
      const p = whaleTimer / 1.6;
      if (p < 1.0) {
        whaleLine.position.set(16 - p * 32, 6.2 - p * 11, -11.5);
        whaleMat.opacity = Math.sin(p * Math.PI) * 0.96;
      } else { whaleMat.opacity = 0; whaleTimer = -1; }
    }

    // ── Interior Worlds Animations ──
    if (planetWorld.visible) {
      pwEarth.rotation.y += dt * 0.015;
      pwClouds.rotation.y += dt * 0.024;
      pwMoon.rotation.y += dt * 0.03;
    }
    if (universeWorld.visible) {
      uwGalaxyBg.rotation.z += dt * 0.07;
      if (holoInnerRef) {
        const rotor = holoInnerRef.getObjectByName('holo_deck_rotor');
        if (rotor) rotor.rotation.y += dt * (0.40 + pulse * 0.35);
      }
      if (emblemCoinRef) {
        emblemCoinRef.rotation.y = Math.sin(t * 0.58) * 0.40;
        uwCoinPivot.position.y = 0.72 + Math.sin(t * 0.9) * 0.14;
      }
    }
    if (marketWorld.visible) {
      mwRocksPivot.rotation.y -= dt * 0.06;
      mwCandlesPivot.rotation.y += dt * 0.08;
      for (let i = 0; i < mwCoinsList.length; i++) {
        const c = mwCoinsList[i];
        const a = c.ang + t * c.spd;
        c.mesh.position.set(Math.cos(a) * c.rad, c.yOff + Math.sin(t * 1.15 + c.idx) * 0.25, Math.sin(a) * c.rad);
        c.mesh.rotation.y += dt * (0.85 + c.idx * 0.1);
        c.mesh.rotation.x = Math.sin(t * 0.6 + c.idx) * 0.16;
      }
    }

    // ── Camera Choreography + Hyperdrive Warp + Auto-Tour + Pilot Free-Drift ──
    if (runtime.zoomTargetId) {
      runtime.zoomElapsed += dt;
      const p = Math.min(1, runtime.zoomElapsed / runtime.zoomDuration);
      const ease = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      _vec3.set(runtime.panX, 0.15 + runtime.panY, 13.8 + runtime.panZ);
      const destCam = _vec3b.copy(runtime.zoomTargetPos).add(_vec3c.set(0, 0.15, 2.2));
      camera.position.lerpVectors(_vec3, destCam, ease);
      camera.lookAt(runtime.zoomTargetPos);
      // Hyperdrive FOV stretch!
      camera.fov = p < 0.62 ? THREE.MathUtils.lerp(44, 72, p / 0.62) : THREE.MathUtils.lerp(72, 48, (p - 0.62) / 0.38);
      camera.updateProjectionMatrix();

      // Animate warp streaks rushing past camera
      const warpEnv = Math.sin(p * Math.PI);
      warpLines.forEach((wl) => {
        wl.zOff = (wl.zOff + dt * wl.spd) % 14;
        wl.line.position.z = wl.zOff;
        wl.mat.opacity = warpEnv * 0.78;
      });

      if (p >= 0.85 && !runtime.zoomSwitched) {
        runtime.zoomSwitched = true;
        const id = runtime.zoomTargetId;
        resetInteriorCamera(id);
        runtime.orbitYaw = runtime.targetOrbitYaw;
        runtime.orbitPitch = runtime.targetOrbitPitch;
        runtime.orbitDist = runtime.targetOrbitDist + 1.8;
        applyWorldVisibility(id);
        onSelectTarget?.(id);
      }
      if (p >= 1) {
        runtime.zoomTargetId = null;
        warpGroup.visible = false;
        audio.setDuck(false);
      }
    } else if (runtime.world === 'diorama' && runtime.cameraMode === 'tour') {
      runtime.tourT = (runtime.tourT + dt * 0.048) % 1;
      tourCurve.getPointAt(runtime.tourT, camera.position);
      tourLookCurve.getPointAt(runtime.tourT, _vec3);
      camera.lookAt(_vec3);
      camera.fov = THREE.MathUtils.damp(camera.fov, 46, 4.0, dt);
      camera.updateProjectionMatrix();
    } else if (runtime.world === 'diorama') {
      if (runtime.cameraMode === 'pilot') {
        const accel = 5.5;
        if (keysPressed.has('ArrowLeft') || keysPressed.has('KeyA')) runtime.velX -= accel * dt;
        if (keysPressed.has('ArrowRight') || keysPressed.has('KeyD')) runtime.velX += accel * dt;
        if (keysPressed.has('ArrowUp') || keysPressed.has('KeyW')) runtime.velZ -= accel * dt;
        if (keysPressed.has('ArrowDown') || keysPressed.has('KeyS')) runtime.velZ += accel * dt;
        const damp = Math.exp(-3.4 * dt);
        runtime.velX *= damp; runtime.velY *= damp; runtime.velZ *= damp;
        runtime.panX = THREE.MathUtils.clamp(runtime.panX + runtime.velX * dt, -5.2, 5.2);
        runtime.panY = THREE.MathUtils.clamp(runtime.panY + runtime.velY * dt, -2.1, 2.4);
        runtime.panZ = THREE.MathUtils.clamp(runtime.panZ + runtime.velZ * dt, -4.5, 2.5);
        camera.position.set(runtime.panX, 0.15 + runtime.panY, 13.8 + runtime.panZ);
        camera.lookAt(runtime.panX * 0.45, -0.05 + runtime.panY * 0.35, -1.2);
      } else {
        runtime.panX = THREE.MathUtils.damp(runtime.panX, runtime.targetPanX, 7.2, dt);
        runtime.panY = THREE.MathUtils.damp(runtime.panY, runtime.targetPanY, 7.2, dt);
        runtime.panZ = THREE.MathUtils.damp(runtime.panZ, 0, 5.0, dt);
        camera.position.set(runtime.panX, 0.15 + runtime.panY, runtime.wideMode ? 12.2 : 13.8);
        camera.fov = THREE.MathUtils.damp(camera.fov, runtime.wideMode ? 52 : 44, 6.0, dt);
        camera.updateProjectionMatrix();
        camera.lookAt(runtime.panX * 0.28, -0.05 + runtime.panY * 0.22, -0.8);
      }
      // Subtle stereo spatial panning based on camera horizontal angle
      audio.setPan(THREE.MathUtils.clamp(camera.position.x / 10.0, -0.5, 0.5));
    } else {
      runtime.orbitYaw = THREE.MathUtils.damp(runtime.orbitYaw, runtime.targetOrbitYaw, 7.2, dt);
      runtime.orbitPitch = THREE.MathUtils.damp(runtime.orbitPitch, runtime.targetOrbitPitch, 7.2, dt);
      runtime.orbitDist = THREE.MathUtils.damp(runtime.orbitDist, runtime.targetOrbitDist, 7.2, dt);
      camera.fov = THREE.MathUtils.damp(camera.fov, 48, 6.0, dt);
      camera.updateProjectionMatrix();
      const cp = Math.cos(runtime.orbitPitch);
      camera.position.set(
        Math.sin(runtime.orbitYaw) * cp * runtime.orbitDist,
        Math.sin(runtime.orbitPitch) * runtime.orbitDist + 0.45,
        Math.cos(runtime.orbitYaw) * cp * runtime.orbitDist
      );
      clampInteriorCamera(runtime.world, camera.position);
      camera.lookAt(0, runtime.world === 'planet' ? 0.65 : (runtime.world === 'universe' ? -0.1 : 0.15), -1.6);
      audio.setPan(THREE.MathUtils.clamp(Math.sin(runtime.orbitYaw) * 0.45, -0.5, 0.5));
    }

    starPoints.position.copy(camera.position);

    // Subtle volumetric God Ray shaft pass tracking active star
    if (godRayPass && godRayPass.enabled) {
      const activeStarPos = runtime.world === 'planet' ? pwStar.group.position : heroStar.group.position;
      _vec3.copy(activeStarPos).project(camera);
      const sx = _vec3.x * 0.5 + 0.5;
      const sy = _vec3.y * 0.5 + 0.5;
      const offAxisFade = THREE.MathUtils.clamp(1.25 - Math.hypot(sx - 0.5, sy - 0.5) * 0.68, 0.30, 1.0);
      godRayPass.uniforms.uLightPos.value.set(sx, sy);
      godRayPass.uniforms.uIntensity.value = getQualityProfile(runtime.quality).godRay * (_vec3.z < 1.0 ? offAxisFade : 0.22);
    }

    updateHeroCardAnchors();

    if (composer && !glProbe.software) composer.render();
    else renderer.render(scene, camera);

    if (!document.hidden && !runtime.paused) {
      if (glProbe.software) {
        setTimeout(() => {
          if (!runtime.disposed && !document.hidden && !runtime.paused) runtime.rafId = requestAnimationFrame(animate);
        }, 80);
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
    runtime.rafId = requestAnimationFrame(animate);
  }
  function stopLoop() {
    if (runtime.rafId) { cancelAnimationFrame(runtime.rafId); runtime.rafId = null; }
  }

  const onPointerDown = (e) => {
    if (runtime.paused || runtime.zoomTargetId) return;
    runtime.dragging = true;
    runtime.dragMoved = 0;
    runtime.lastX = e.clientX;
    runtime.lastY = e.clientY;
    try { canvas.setPointerCapture?.(e.pointerId); } catch {}
  };
  const onPointerMove = (e) => {
    if (!runtime.dragging || runtime.paused || runtime.zoomTargetId) return;
    const dx = e.clientX - runtime.lastX;
    const dy = e.clientY - runtime.lastY;
    runtime.lastX = e.clientX;
    runtime.lastY = e.clientY;
    runtime.dragMoved += Math.hypot(dx, dy);
    if (runtime.dragMoved > 5) markInteracted();

    if (runtime.world === 'diorama') {
      const b = getPanBounds();
      const s = runtime.wideMode ? 0.012 : 0.0068;
      runtime.targetPanX = THREE.MathUtils.clamp(runtime.targetPanX - dx * s, -b.maxX, b.maxX);
      runtime.targetPanY = THREE.MathUtils.clamp(runtime.targetPanY + dy * s, -b.maxY, b.maxY);
      if (runtime.cameraMode === 'pilot') {
        runtime.velX -= dx * 0.02;
        runtime.velY += dy * 0.015;
      }
    } else {
      runtime.targetOrbitYaw -= dx * 0.006;
      const minPitch = runtime.world === 'planet' ? 0.02 : -0.28;
      runtime.targetOrbitPitch = THREE.MathUtils.clamp(runtime.targetOrbitPitch + dy * 0.0045, minPitch, 0.85);
    }
  };
  const onPointerUp = (e) => {
    if (!runtime.dragging) return;
    runtime.dragging = false;
    if (runtime.dragMoved < 10 && !runtime.zoomTargetId && !runtime.paused) {
      const rect = canvas.getBoundingClientRect();
      _ndc.x = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 2 - 1;
      _ndc.y = -((e.clientY - rect.top) / Math.max(1, rect.height)) * 2 + 1;
      _raycaster.setFromCamera(_ndc, camera);

      const isVis = (obj) => {
        let cur = obj;
        while (cur) { if (!cur.visible) return false; cur = cur.parent; }
        return true;
      };

      // Priority 1: Floating 3D Crypto Coins
      const coinHits = _raycaster.intersectObjects(coinPickTargets.filter(isVis), false);
      if (coinHits.length > 0 && coinHits[0].object?.userData?.coinSym) {
        const ref = coinHits[0].object.userData.coinRef;
        if (ref) ref.pulse = 1.0;
        audio.playTone('coin');
        onInspectCoin?.({ symbol: coinHits[0].object.userData.coinSym, screenX: e.clientX - rect.left, screenY: e.clientY - rect.top });
        return;
      }

      // Priority 2: ISS Station Modules & Space Elevator Landmarks
      if (runtime.world === 'planet') {
        const lmHits = _raycaster.intersectObjects(landmarkPickTargets.filter(isVis), false);
        if (lmHits.length > 0 && lmHits[0].object?.userData?.landmarkId) {
          const id = lmHits[0].object.userData.landmarkId;
          const info = ISS_LANDMARKS[id];
          if (info) {
            audio.playTone('landmark');
            onInspectLandmark?.({ id, title: info.title, subtitle: info.subtitle, stats: info.stats, screenX: e.clientX - rect.left, screenY: e.clientY - rect.top });
            return;
          }
        }
      }

      // Priority 3: Top-3 Player Trophies orbiting Nova Planet
      if (runtime.world === 'diorama') {
        const trHits = _raycaster.intersectObjects(trophyPickTargets.filter(isVis), false);
        if (trHits.length > 0 && trHits[0].object?.userData?.trophyRank) {
          const rank = trHits[0].object.userData.trophyRank;
          const p = topPlayersData.find((x) => x.rank === rank) || topPlayersData[0];
          audio.playTone('trophy');
          onInspectTrophy?.({ rank: p.rank, name: p.name, value: p.value, screenX: e.clientX - rect.left, screenY: e.clientY - rect.top });
          return;
        }
        // Priority 4: Hero destination warp-jump
        const hits = _raycaster.intersectObjects(pickTargets, false);
        if (hits.length > 0 && hits[0].object?.userData?.targetId) focusTarget(hits[0].object.userData.targetId);
      }
    }
  };
  const onWheel = (e) => {
    if (runtime.paused || runtime.world === 'diorama') return;
    e.preventDefault();
    const minDist = runtime.world === 'market' ? 6.6 : 5.4;
    runtime.targetOrbitDist = THREE.MathUtils.clamp(runtime.targetOrbitDist + e.deltaY * 0.006, minDist, 15.5);
  };
  const onKeyDown = (e) => keysPressed.add(e.code);
  const onKeyUp = (e) => keysPressed.delete(e.code);
  const onVisibilityChange = () => (document.hidden ? stopLoop() : startLoop());
  const onContextLost = (e) => { e.preventDefault(); runtime.contextLost = true; stopLoop(); };
  const onContextRestored = () => { runtime.contextLost = false; startLoop(); };

  canvas.addEventListener('pointerdown', onPointerDown);
  window.addEventListener('pointermove', onPointerMove, { passive: true });
  window.addEventListener('pointerup', onPointerUp, { passive: true });
  window.addEventListener('pointercancel', onPointerUp, { passive: true });
  canvas.addEventListener('wheel', onWheel, { passive: false });
  window.addEventListener('keydown', onKeyDown, { passive: true });
  window.addEventListener('keyup', onKeyUp, { passive: true });
  window.addEventListener('resize', resize, { passive: true });
  document.addEventListener('visibilitychange', onVisibilityChange);
  canvas.addEventListener('webglcontextlost', onContextLost, false);
  canvas.addEventListener('webglcontextrestored', onContextRestored, false);

  applyQuality(runtime.quality);

  return {
    async compileShaders(onProgress) {
      resize();
      onProgress?.(8);
      const tasks = [
        () => loadCubeSky(),
        () => loadTex('earthDay', '/static/textures/explore/v76_earth_day_4k.jpg', true),
        () => loadTex('earthNight', '/static/textures/explore/v76_earth_night_4k.jpg', true),
        () => loadTex('earthClouds', '/static/textures/explore/v76_earth_clouds_4k.jpg', false),
        () => loadTex('earthNormal', '/static/textures/explore/v76_earth_normal_4k.jpg', false),
        () => loadTex('earthRough', '/static/textures/explore/v76_earth_rough_4k.jpg', false),
        () => loadTex('sunPlasma', '/static/textures/explore/v76_sun_plasma_2k.jpg', true),
        () => loadTex('galaxy', '/static/textures/explore/v76_galaxy_2k.jpg', true),
        () => loadTex('moon', '/static/textures/explore/v76_moon_albedo_2k.jpg', true),
        () => loadTex('asteroidAlbedo', '/static/textures/explore/v76_asteroid_albedo_1536.jpg', true),
        () => loadTex('asteroidNormal', '/static/textures/explore/v76_asteroid_normal_1536.jpg', false),
        () => loadGlb('iss', '/static/models/explore/nova_iss_elevator.glb'),
        () => loadGlb('cruiser', '/static/models/explore/nova_cruiser.glb'),
        () => loadGlb('holoDeck', '/static/models/explore/nova_holo_deck.glb'),
        () => loadGlb('coins', '/static/models/explore/nova_crypto_coins_v75.glb'),
        () => loadGlb('asteroids', '/static/models/explore/nova_asteroids.glb'),
        () => loadGlb('cockpit', '/static/models/explore/nova_cockpit_frame.glb'),
        () => loadGlb('emblem', '/static/models/explore/nova_emblem_coin.glb'),
      ];
      let done = 0;
      await Promise.all(tasks.map((fn) => fn().finally(() => {
        done++;
        onProgress?.(8 + Math.round((done / tasks.length) * 68));
      })));
      applyAssetBindings();
      onProgress?.(84);
      for (const w of ['planet', 'universe', 'market', 'diorama']) {
        applyWorldVisibility(w);
        renderer.compile(scene, camera);
      }
      onProgress?.(94);
      await new Promise((r) => requestAnimationFrame(r));
      if (composer && !glProbe.software) composer.render();
      else renderer.render(scene, camera);
      onProgress?.(100);
    },
    focusTarget,
    returnToSpace,
    resetView: returnToSpace,
    resetDestinationCamera: resetInteriorCamera,
    nudgeView,
    toggleWideMode,
    setQuality: applyQuality,
    getQuality: () => runtime.quality,
    setCameraMode,
    getCameraMode: () => runtime.cameraMode,
    setAudioEnabled: (on) => audio.setEnabled(on),
    selectTrack: (idx) => audio.selectTrack(idx),
    getTrackIndex: () => audio.getTrackIndex(),
    setVolume: (v) => audio.setVolume(v),
    setMusicReactive: (on) => { runtime.musicReactive = Boolean(on); },
    playUiTone: (kind) => audio.playTone(kind),
    triggerWhalePulse,
    setMarketSentiment(avgChangePct) {
      const val = Number(avgChangePct || 0);
      if (val >= 1.5) targetAuraColor.setHex(0x2ce8a2);      // Bullish emerald-cyan
      else if (val <= -1.5) targetAuraColor.setHex(0xe8486c); // Bearish crimson
      else targetAuraColor.setHex(0x8c56ff);                  // Neutral violet-amber
    },
    setEconomyActivity({ wallets, topPlayers } = {}) {
      if (Number.isFinite(Number(wallets))) {
        earthMat.uniforms.uCityBoost.value = THREE.MathUtils.clamp(Number(wallets) / 220, 0.25, 1.35);
      }
      if (Array.isArray(topPlayers) && topPlayers.length) {
        topPlayersData = topPlayers.slice(0, 3).map((p, i) => ({
          rank: i + 1,
          name: String(p.name || `Player #${i + 1}`),
          value: `${Number(p.value || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })} NOVA`,
        }));
      }
    },
    setCandlestickData: updateCandlestickRing,
    captureSnapshot() {
      audio.playTone('photo');
      if (composer && !glProbe.software) composer.render();
      else renderer.render(scene, camera);
      try { return canvas.toDataURL('image/png'); } catch { return null; }
    },
    setPaused(paused) {
      runtime.paused = Boolean(paused);
      if (runtime.paused) stopLoop();
      else { resize(); startLoop(); }
    },
    dispose() {
      runtime.disposed = true;
      stopLoop();
      audio.dispose();
      canvas.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointercancel', onPointerUp);
      canvas.removeEventListener('wheel', onWheel);
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      canvas.removeEventListener('webglcontextlost', onContextLost);
      canvas.removeEventListener('webglcontextrestored', onContextRestored);
      Object.values(loadedTextures).forEach((t) => t?.dispose?.());
      cubeSkyTex?.dispose?.();
      envTex?.dispose?.();
      [starMat, earthMat, cloudMat, atmoMat, auroraMat, sunSurfaceMat, coronaMat, galaxyMat, moonMat, bhDioramaMat, bhInteriorMat, jetMatTop, dpMat, dustMat, debMat].forEach((m) => m?.dispose?.());
      composer?.dispose?.();
      renderer.dispose();
    },
  };
}

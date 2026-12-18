# Nova System v7.1 — Changelog & Ultra-Fidelity 3D Upgrade

## 1. High-Resolution Texture & 3D Model Pack (~31 MB, 100% Local Self-Hosted)
- **4K/2K PBR & Equirectangular Space Textures (`nova/web/static/textures/explore/`)**:
  - `space_skybox_4k.jpg` (4096×2048) & `galaxy_nebula_4k.jpg` (4096×2048) + `galaxy_dust_2k.png` RGBA dust veil
  - `planet_albedo_4k.jpg`, `planet_normal_2k.png` (Sobel normal map), `planet_roughness_2k.png`, `planet_emissive_2k.png` (glowing fissures), and `planet_clouds_4k.jpg`
  - `blackhole_disk_2k.png` & `blackhole_halo_2k.png` accretion & gravitational lensing maps
  - `coin_albedo_2k.jpg` & `coin_normal_2k.png` Damascus steel + engraved runic surface maps
  - `station_hull_albedo_2k.png`, `station_hull_normal_2k.png`, `station_hull_emissive_2k.png` titanium orbital hull maps
- **Bespoke Binary GLTF 2.0 `.glb` 3D Models (`nova/web/static/models/explore/`)**:
  - `nova_orbital_station.glb` — Multi-ring rotating orbital station with central spire, geodesic cupola, twin counter-rotating habitat rings, radial spokes, solar wings, and comms array
  - `nova_emblem_coin.glb` — Sculpted Nova Coin sanctuary inspired by the Nova emblem: Damascus runic coin face, beveled 3D `"N"` crest, 4-point star gem flare, twin orbital plasma rings, 6 orbiting mini coins, and cosmic basalt ruins
  - `nova_horizon_probe.glb` — Relativistic black-hole telemetry probe with gold thermal shield, twin gimbals, and 6 orbiting monolith shards
- **Vendored Local Post-Processing & Loaders (`nova/web/static/vendor/three/`)**:
  - Bundled `EffectComposer`, `RenderPass`, `UnrealBloomPass`, `ShaderPass`, `OutputPass`, `GLTFLoader`, and dependencies with zero external CDNs.

## 2. Ray-Marched Off-Screen God Rays & Spline Fly-In Transitions (`nova/web/static/nova-explore-3d.js`)
- **Off-Screen Crepuscular Volumetric Light Shafts + UnrealBloom**:
  - Upgraded `VOLUMETRIC_GOD_RAYS_SHADER` so even when looking away from the star/singularity, directional ray-marched shafts and atmospheric rim scattering continue illuminating the peripheral field of view and interior chambers.
- **Smooth Spline Fly-In Breach**:
  - Clicking any celestial target or quick-dock chip initiates a multi-stage quintic spline fly-in with FOV swell, chromatic warp streaks, and seamless entry into the destination 3D chamber.
- **3 Dedicated Interior 3D Worlds + Free Orbit Camera**:
  - Entering **Nova Planet**, **Nova Universe**, or **Black Hole Market** keeps WebGL live behind the HUD (`Orbital Station`, `Hall of the Nova Coin`, `Event Horizon`) with full pointer-drag 3D orbit, pinch/wheel zoom, and camera reset.

## 3. Floating Draggable Spatial HUD & Batch Cache Downloader (`nova/web/index.html`, `nova/web/static/nova.css`, `nova/web/static/nova.js`)
- **Spatial Cockpit Interface**:
  - Staggered glowing spatial cards (`.spatial-card`) with draggable header handles (`.spatial-drag-handle`), per-card collapse toggle (`–`/`+`), `⟲ Camera`, `⊞ Reset Cards`, and `👁 Hide/Show HUD` controls.
- **31 MB Cache API Preloader**:
  - Streams and caches the full 3D pack into `nova-explore-v7.1` on first entry with real-time MB download + shader compilation progress bars for instant subsequent launches.

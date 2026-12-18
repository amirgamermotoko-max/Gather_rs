# Nova System v7.2 — Real-Space 3D & Filmic Lighting Overhaul

## Key Fixes & Improvements from v7.1

- **Razor-Sharp 24MP Dark-Void 360° CubeMap (`cubemap/{px,nx,py,ny,pz,nz}.jpg`)**:
  - Replaced the single stretched 4K equirectangular skybox (`space_skybox_4k.jpg`) with 6 seamless `2048×2048` astronomical skybox faces painted over a deep pitch-black (`#010205`) cosmos void.
  - Eliminated full-sky purple/cyan nebula washes and added 7 subtle distant spiral micro-galaxies + realistic Planck-temperature star clusters across empty space.
- **Fixed Center-Screen Shader Dot Bug (`VOLUMETRIC_GOD_RAYS_SHADER`)**:
  - Removed the `vUv - vec2(0.5) + 1e-4` UV normalization singularity and attenuated directional scatter smoothly near screen center so no flickering bright pixel artifact ever appears regardless of camera orientation.
- **Subtle Filmic ACES Exposure, High-Threshold Bloom & Controlled Light Shafts**:
  - Calibrated `toneMappingExposure` (`0.88`), `environmentIntensity` (`0.44`), scene lights, and `UnrealBloomPass` (`threshold = 0.92`, `strength = 0.22–0.28`) to stop texture whiteout while preserving metallic highlights.
  - Toned down Volumetric God Rays by ~65% for realistic subtle light shafts and off-screen atmospheric rim bounce.
- **Pitch-Black Event Horizon + Orbiting 3D Crypto Tokens (`nova_crypto_tokens.glb`)**:
  - Enforced an opaque `#000000` Event Horizon core (`depthWrite: true`), switched the accretion swirl to `NormalBlending` + razor-thin `GRAV_LENS_FRAG` photon ring so the black hole never blows out into blinding white glare.
  - Added sculpted 3D **BTC, SOL, ETH, TON, and NOVA** coins orbiting and tumbling around the Black Hole in both outer space and the Event Horizon interior scene.
- **Cratered Orbiting Moon for Nova Planet (`nova_planet_moon.glb` + NASA LRO 2K Regolith Maps)**:
  - Added a sculpted cratered Moon with shepherd asteroids orbiting the Nova Planet in both the 360° overview and the Orbital Station interior view.
- **Offline Cache Update (`nova-explore-v7.2`)**:
  - Updated `EXPLORE_ASSET_MANIFEST` and Cache API bucket (`v7.2`) so clients automatically upgrade to the new ~36 MB asset pack.

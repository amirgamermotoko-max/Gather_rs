# Nova System v7.7 Changelog

## Major Fixes
- **Replaced Buggy Noise Audio with 3 Original Cinematic Space Tracks**
  - Removed the raw white-noise / LFO drone synth that caused static artifacts.
  - Added 3 original Interstellar-inspired stereo MP3 loops (192 kbps, 44.1 kHz, seamless cathedral-reverb crossfade) bundled locally in `/nova/web/static/audio/`:
    1. `event_horizon_organ.mp3` — Solemn D-minor cathedral pipe organ
    2. `orbital_piano.mp3` — Intimate felt grand piano in orbit
    3. `time_dilation.mp3` — Soft 1Hz felt pulse & glass sky pads
- **Rebuilt True Schwarzschild Ray-Marched Black Hole**
  - Pure pitch-black event horizon shadow core (`vec3(0.0)` inside Schwarzschild radius) with zero white halo washout.
  - True RK2 geodesic ray-marching (`72 / 44 / 26` steps by quality) bending the real 4K CubeMap skybox stars around the gravitational lens.
  - Shoulder-compressed relativistic Doppler accretion disk so orbiting never blows out into white bloom spheres.
- **Upgraded Star & Scene-Wide Ray-Traced Feel Lighting**
  - Multi-layer 3D FBM solar granulation shader with sunspots, limb darkening, and volumetric corona shell.
  - Aligned warm `PointLight` + shadow-casting `DirectionalLight` (`PCFSoftShadowMap`), live `CubeCamera` reflection probe, and subtle 20-sample God Rays that illuminate the planet, ISS, coins, and asteroids without blinding glare.

## 24 New Features (Explore In Nova v7.7)
### Cosmic Physics & Shaders
1. Real starlight shadows cast across Nova Planet, ISS modules, and space elevator truss
2. Volumetric dust motes catching golden God Rays
3. Relativistic plasma jets erupting from the black hole poles
4. Multi-layer 3D nebula parallax depth sheets
5. Debris streams spiraling inward toward the event horizon

### Living Universe Animations
6. Shimmering aurora borealis ribbons over Nova Planet's magnetic poles
7. Comet flybys with glowing blue ion tails
8. Docking shuttle ferrying smoothly between orbit and the ISS station
9. Orbiting micro-satellites with pulsing navigation beacons

### Camera & Exploration
10. Hyperdrive warp-jump transition with star streaks and FOV stretch between destinations
11. Tap ISS modules and orbital landmarks for live inspector cards
12. Cinematic Auto-Tour camera director mode (`Tour` button in top bar)
13. Clean HUD-free Photo Mode with instant PNG snapshot download (`Camera` button)
14. Gentle cockpit Pilot Free-Drift mode (`Pilot` button, WASD / arrow keys / D-pad inertia)

### Live Economy in 3D
15. Live Market Sentiment / Fear & Greed aura around the black hole
16. Planet night-side city lights scaled dynamically by active wallet count
17. 3D holographic candlestick ring updating in real time inside Market / Universe views
18. Whale Alert bright meteor pulses on major market swings (`>= 4%`)
19. Floating 3D Top-3 player trophies orbiting Nova Planet (tap to inspect)

### Audio & Music Experience
20. Mini in-cockpit music player drawer with track switcher, animated EQ bars, power toggle, and volume slider
21. Soft hyperdrive warp whoosh & gentle crystal UI chimes
22. Spatial stereo panning reacting to camera yaw
23. Music-reactive holographic ring pulse driven by Web Audio `AnalyserNode` (toggleable)
24. Automatic smooth volume ducking during cinematic zoom transitions

## Notes
- Default graphics quality remains set to **Ultra (Max)**.
- Zero external CDNs required for audio, textures, `.glb` models, or Three.js modules.
- `BOT_TOKEN` and `MONGO_URI` remain intentionally blank in `config.py`.

# Nova System v7.6 — Changelog

## Highlights
- **Dark Cosmic IBL & ACES Filmic Bloom**: Replaced the blinding white `RoomEnvironment` and double-stacked additive galaxy/disk layers with a calibrated Dark Cosmic PMREM environment, `ACESFilmicToneMapping` (`exposure = 0.96`), and high-threshold selective bloom (`strength: 0.17, threshold: 1.15`).
- **4K 6-Face Skybox & Planet PBR Pack**: Seamless `2048×2048 × 6` CubeMap skybox, 4K Earth-like planet albedo, night lights, clouds, ocean/continent specular roughness map, and 4K normal relief (`v76_*`). Regenerated clean moon map (`v76_moon_albedo_2k.jpg`) with no baked text.
- **Golden Plasma Star & Ray-Traced God Rays**: Realistic animated golden-amber plasma star with procedural solar flare arcs and a subtle screen-space occluded volumetric God Ray pass that softly lights the cockpit even off-axis.
- **Nova Planet Redesign — ISS Station & Space Elevator**: Replaced the oversized fantasy rings with a realistically scaled ISS-inspired modular orbital station (`nova_iss_elevator.glb`) connected to the surface by a carbon-nanotube space elevator tether and animated climber pod, plus a live UTC day-night terminator.
- **Full Ray-Marched Black Hole**: Upgraded Event Horizon with a GPU ray-marched Schwarzschild gravitational lensing shader featuring relativistic Doppler shift (44 / 28 / 18 steps based on quality tier).
- **Cruiser Flybys & Meteor Shower**: Added `nova_cruiser.glb` background flybys with thruster trails and a dynamic meteor shower behind the black hole.
- **Camera Collision Lock**: Strictly clamps interior camera positions so users never clip inside Nova Planet, the ISS station, the Holo Deck, or the Black Hole.
- **Panel Resize & Minimize Pill Dock**: Every floating interior card now has a bottom-right drag-to-resize grip and a minimize button that docks cards into a bottom-left corner pill dock with spring restore animations.
- **Top-Bar Quality Toggle (Default: Ultra) & Deep-Space Audio**: Added `Ultra / Balanced / Smooth` quality toggle (persisted in `localStorage`, defaulting to `Ultra`) and a local Web Audio deep-space ambience + subtle UI tone toggle.
- **Interactive 3D Crypto Coin Tooltips**: Tapping floating 3D `BTC`, `ETH`, `SOL`, `NOVA`, or `TON` coins displays a chamfered glass tooltip with live USD price, 24h change, and a shortcut straight into its chart.
- **Clean Packaging**: Removed obsolete `v75` textures, `nova_citadel_rings.glb`, and `nova_orbital_station.glb`. Deduplicated `#exploreDpad` listener. Preserved `config.py` blank secrets (`BOT_TOKEN = ""`, `MONGO_URI = ""`) and `deploy/`. Archive stays comfortably below Cloud Run's 29 MB proxy limit.

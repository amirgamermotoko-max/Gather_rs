# Nova System v7.5 — Landscape Sci-Fi Cockpit Redesign

## Highlights
- **Reference-Faithful 3D Landscape Cockpit Diorama (`nova-explore-3d.js`)**:
  - Vibrant **electric cyan (`#38e4ff`), electric violet (`#9b5cff`), and molten solar gold (`#ffaa3b`)** lighting palette matching the target cockpit artwork.
  - **Left Hero — Nova Planet**: Night-lit Earth-like planet with city-lights emissive map, moving cloud sphere, Fresnel atmospheric halo, twin glowing rings (`nova_citadel_rings.glb`), soaring Citadel spire, and docking hub.
  - **Right Hero — Nova Universe**: Luminous golden-violet spiral galaxy hovering above a tiered rotating holographic projection deck (`nova_holo_deck.glb`).
  - **Center-Bottom Hero — Market Black Hole**: Pitch-black event horizon core with swirling golden-violet accretion vortex, rocky foreground asteroids (`nova_asteroids.glb`), and 5 floating 3D crypto tokens (**BTC, ETH, SOL, NOVA, TON** via `nova_crypto_coins_v75.glb`).
  - **Cockpit Framing**: Curved lower-left and lower-right dark obsidian cockpit cowlings with cyan/violet trim (`nova_cockpit_frame.glb`).
- **Exact Matching Cockpit HUD (`index.html`, `nova.css`, `nova.js`)**:
  - Top-left circular `←` back button + ringed planet icon + `Explore In Nova`; Top-right `● Live` pill + circular `360°` wide-angle range toggle.
  - 3 chamfered neon glass anchor cards (`Nova Planet`, `Nova Universe`, `Market`) dynamically projected from 3D world space with glowing violet `Enter ›` buttons.
  - Animated center `Swipe to explore` hand hint (auto-hides on first interaction).
  - Bottom-left `Welcome to Nova Universe / Discover. Trade. Earn.` chamfered glass strip.
  - Bottom-right circular 4-way **D-Pad** ring supporting both tap and press-and-hold camera steering.
- **Smart Mandatory Landscape Lock**:
  - Automatically attempts `screen.orientation.lock('landscape')` when entering Explore (plus optional fullscreen on user gesture).
  - If blocked or unsupported in portrait mode, displays a sleek animated rotate-to-landscape overlay (`#exploreRotateGate`) until rotated.
  - Safely unlocks orientation on leaving Explore.
- **3 Bespoke Interior 3D Worlds**:
  - Smooth animated camera zoom transition when clicking `Enter ›` or tapping a celestial hero directly in 3D, entering dedicated interior worlds for **Nova Planet (Orbital Station)**, **Nova Universe (Coin Sanctuary)**, and **Market (Event Horizon)** with draggable floating glass cards.
- **Updated 7-Tab Neon Glowing Capsule Bottom Dock**:
  - All 7 tabs (`Home`, `Wallet`, `Games`, `Marketplace`, `Auction`, `Leaderboard`, `Explore`) with crisp line-art SVG icons and the dark rounded-top glass capsule with electric violet bottom glow, kept visible in landscape Explore mode.
- **Fast Sub-10 MB Release Archive**:
  - Total Explore textures + `.glb` models optimized to ~6.4 MB (total archive ~8–9 MB, strictly under Cloud Run's 32 MB HTTP limit) so direct `/download/Nova_system_v7.5.zip` works reliably without HTTP 500 errors.
  - Chunked fallback endpoint `/download-part/:index/:total/Nova_system_v7.5.zip` retained for proxy-resilient downloads.
- **Zero Secrets Committed**:
  - `BOT_TOKEN` and `MONGO_URI` in `config.py` remain blank.
  - `deploy/` left unchanged.

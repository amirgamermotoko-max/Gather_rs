# Nova v5.7 — Change log

## Release scope

Nova v5.7 is a targeted maintenance and UI refinement release based on the Nova v5.5 application. It does not replace the existing product layout with the simplified v5.6 interface.

## Backend reliability

- Fixed the `amount` local-import shadowing in `nova/core/settings.py`, which could break Nova Club plan and auction setting updates.
- Added retry scheduling metadata for interrupted pending operations. Recovery workers now select only due operations and use bounded exponential backoff (30 seconds up to 30 minutes). Existing pending records without retry metadata remain eligible immediately.
- Mines start recovery now fails an operation only when the stake debit was not committed; cashout, cancellation, and loss-cashback recovery are deferred when they encounter transient errors. Stable operation markers remain the source of truth for replay.
- Marketplace create, buy, and listing-cancellation recovery now use bounded backoff. Purchase settlement checks wallet markers and journal steps before deciding that a purchase can be failed. Once any financial effect is recorded, the operation stays pending for reconciliation instead of being reset or charged again.
- Applied the same no-repeat recovery scheduling to the existing Slot and Nova Club recovery workers, and made insufficient-available-balance failures terminal when no debit marker has been applied.
- No database collections, indexes, or shared user document ownership contracts were intentionally changed. Retry fields are additive metadata on existing operation/game documents.

## Mini App refinements

- Preserved the v5.5 page structure and visual identity; did not adopt the v5.6 simplified redesign.
- Added five user-selectable accent palettes: Nova Violet, Deep Ocean, Emerald, Rose Quartz, and Amber Glow.
- Changed the language control display to `EN / فارسی` and refreshed the existing Persian UI phrases to a more conversational style.
- Updated the mobile navigation to Home, Wallet, Games, Marketplace, Auction, and Leaderboard.
- Added wallet total-assets and card-count summaries, plus live listing/auction counts.
- Refined wallet, Marketplace, Auction, and Harem picker presentation; the Harem picker now uses a larger, screen-responsive modal.
- Improved page transitions, card entrance motion, touch states, and the swipe-to-confirm control. Swipe confirmation now requires dragging the handle; tapping the track does not confirm. It supports RTL, keyboard activation, spring-back, and reduced-motion preferences.
- Removed the default blue tap highlight while keeping a visible keyboard focus indicator.
- Updated static asset cache versions to v5.7.

## Validation notes

- Python source compilation and JavaScript syntax validation are part of the release checks.
- Live MongoDB, real Telegram WebView/iOS Safari, and production financial recovery cannot be exercised in this build environment. The server-side recovery logic must still be observed in production logs after deployment.

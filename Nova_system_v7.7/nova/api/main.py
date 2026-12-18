from __future__ import annotations
import asyncio, logging, sys
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import config
from nova.core.db import connect, close, pending_ops
from nova.core.admin import ensure_treasury, recover_admin_ops
from nova.core.time import utcnow
from nova.core.transactions import recover_transfer
from nova.core.market import sweep_marketplace
from nova.core.auction import sweep_auctions, process_auction_settlement
from nova.core.rewards import recover_rewards
from nova.core.lootbox import recover_lootbox_ops
from nova.core.mines import recover_mines_ops
from nova.core.plinko import recover_plinko_ops
from nova.core.slot import recover_slot_ops
from nova.core.club import recover_club_ops
from nova.core.logging import cleanup_admin_logs, flush_log_outbox
from nova.api.routes.public import router as public_router
from nova.api.routes.owner import router as owner_router
from nova.api.routes.explore import router as explore_router
from nova.core.nova_price import ensure_nova_price_ticks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("nova.api")

async def recover_operations() -> None:
    rows = await pending_ops().find({"status": "pending"}).limit(300).to_list(length=300)
    for row in rows:
        try:
            if row.get("kind") == "transfer":
                await recover_transfer(row)
            elif row.get("kind") == "auction_settle":
                await process_auction_settlement(row["_id"])
        except Exception:
            log.exception("Pending operation recovery failed: %s", row.get("_id"))
    await recover_rewards()
    await recover_lootbox_ops()
    await recover_mines_ops()
    await recover_plinko_ops()
    await recover_slot_ops()
    await recover_club_ops()
    await recover_admin_ops()

async def maintenance_loop() -> None:
    while True:
        try:
            await recover_operations()
            await ensure_nova_price_ticks()
            market = await sweep_marketplace()
            auction = await sweep_auctions()
            logs_removed = await cleanup_admin_logs()
            outbox_sent = await flush_log_outbox()
            if market.get("expired") or auction.get("expired") or logs_removed or outbox_sent:
                log.info("maintenance market=%s auction=%s admin_logs_removed=%s log_outbox_sent=%s", market, auction, logs_removed, outbox_sent)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Nova maintenance loop")
        await asyncio.sleep(config.SWEEPER_INTERVAL_SECONDS)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect()
    await ensure_treasury()
    task = asyncio.create_task(maintenance_loop(), name="nova-maintenance")
    app.state.maintenance_task = task
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await close()

app = FastAPI(title="Nova Mini App API", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=config.ALLOWED_ORIGINS or [], allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-Telegram-Init-Data"])
app.include_router(public_router)
app.include_router(owner_router)
app.include_router(explore_router)

web_dir = Path(__file__).resolve().parent.parent / "web"


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    emblem = web_dir / "static" / "nova-emblem.jpg"
    if emblem.is_file():
        return FileResponse(emblem, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="16" fill="#0d1226"/><text x="32" y="45" text-anchor="middle" font-size="38" font-family="sans-serif" fill="#9d8aff">N</text></svg>'
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("nova.api.main:app", host=config.API_HOST, port=config.API_PORT, reload=False)

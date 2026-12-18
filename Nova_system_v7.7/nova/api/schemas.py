from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Any

class TransferQuoteIn(BaseModel):
    wallet_address: str = Field(min_length=32, max_length=32, pattern=r"^nova_[1-9A-HJ-NP-Za-km-z]{27}$")
    amount: str

class TransferConfirmIn(TransferQuoteIn):
    idempotency_key: str = Field(min_length=8, max_length=128)
    comment: str = Field(default="", max_length=180)

class ListingCreateIn(BaseModel):
    character_id: int = Field(gt=0)
    price: str
    idempotency_key: str = Field(min_length=8, max_length=128)

class ListingActionIn(BaseModel):
    listing_id: str = Field(min_length=8, max_length=80)
    idempotency_key: str = Field(min_length=8, max_length=128)

class AuctionCreateIn(BaseModel):
    character_id: int = Field(gt=0)
    base_price: str
    idempotency_key: str = Field(min_length=8, max_length=128)

class BidIn(BaseModel):
    auction_id: str = Field(min_length=8, max_length=80)
    amount: str
    idempotency_key: str = Field(min_length=8, max_length=128)

class AuctionActionIn(BaseModel):
    auction_id: str = Field(min_length=8, max_length=80)

class RedeemIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)

class DailyClaimIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)

class LootboxOpenIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    box_id: Optional[str] = Field(default=None, min_length=2, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")

class ClubPurchaseIn(BaseModel):
    days: int = Field(ge=1, le=365)
    idempotency_key: str = Field(min_length=8, max_length=128)

class CashbackWithdrawIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)

class SlotPlayIn(BaseModel):
    stake: str
    idempotency_key: str = Field(min_length=8, max_length=128)

class OwnerClubGrantIn(BaseModel):
    user_id: int = Field(gt=0)
    days: int = Field(ge=1, le=3650)
    idempotency_key: str = Field(min_length=8, max_length=128)

class LootboxFreeGrantIn(BaseModel):
    box_id: str = Field(min_length=2, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    target: str = Field(min_length=1, max_length=32)
    idempotency_key: str = Field(min_length=8, max_length=128)

class MinesStartIn(BaseModel):
    mode: str = Field(min_length=1, max_length=16)
    stake: str
    custom_bombs: Optional[int] = Field(default=None, ge=1, le=24)
    idempotency_key: str = Field(min_length=8, max_length=128)

class MinesRevealIn(BaseModel):
    game_id: str = Field(min_length=8, max_length=160)
    cell: int = Field(ge=0, le=24)

class MinesCashoutIn(BaseModel):
    game_id: str = Field(min_length=8, max_length=160)


class PlinkoDropIn(BaseModel):
    risk: str = Field(min_length=3, max_length=6, pattern=r"^(low|medium|high)$")
    stake: str
    idempotency_key: str = Field(min_length=8, max_length=128)

class SettingsUpdateIn(BaseModel):
    values: dict[str, Any]

class AirdropCreateIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    reward: str
    max_uses: Optional[int] = Field(default=None, ge=1, le=100000)

class TreasuryTransferIn(BaseModel):
    user_id: int = Field(gt=0)
    amount: str
    idempotency_key: str = Field(min_length=8, max_length=128)

class TreasuryBurnIn(BaseModel):
    amount: str
    idempotency_key: str = Field(min_length=8, max_length=128)


class OwnerUserBalanceAdjustIn(BaseModel):
    user_id: int = Field(gt=0)
    available_delta: str = Field(default="0.00", min_length=1, max_length=64)
    locked_delta: str = Field(default="0.00", min_length=1, max_length=64)
    cashback_delta: str = Field(default="0.00", min_length=1, max_length=64)
    idempotency_key: str = Field(min_length=8, max_length=128)

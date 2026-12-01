from datetime import datetime
from pydantic import BaseModel, Field


class CartItemAdd(BaseModel):
    drink_id: int = Field(..., gt=0, description="Сусын ID-і")
    quantity: int = Field(1, ge=1, le=50, description="Порция саны (1..50)")


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=1, le=50, description="Жаңа порция саны (1..50)")


class CartItemRead(BaseModel):
    id: int
    drink_id: int
    drink_name_kk: str
    drink_name_ru: str
    volume_ml: int
    hydration_factor: float
    price_kzt: float
    image_icon: str
    quantity: int
    subtotal_ml: int
    subtotal_effective_ml: int
    subtotal_price: float

    model_config = {"from_attributes": True}


class CartSummary(BaseModel):
    items: list[CartItemRead]
    total_items: int
    total_volume_ml: int
    total_effective_ml: int
    total_calories: int
    total_price: float


class IntakeOrderCreate(BaseModel):
    note: str | None = Field(None, max_length=255, description="Есепке қосымша ескертпе")


class IntakeOrderItemRead(BaseModel):
    id: int
    drink_id: int | None
    drink_name_snapshot: str
    quantity: int
    volume_ml_each: int
    subtotal_ml: int
    hydration_factor: float

    model_config = {"from_attributes": True}


class IntakeOrderRead(BaseModel):
    id: int
    user_id: int
    total_volume_ml: int
    effective_hydration_ml: int
    total_calories: int
    note: str | None
    status: str
    created_at: datetime
    items: list[IntakeOrderItemRead]

    model_config = {"from_attributes": True}
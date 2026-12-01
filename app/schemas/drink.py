from datetime import datetime
from pydantic import BaseModel, Field


class CategoryBase(BaseModel):
    name_kk: str = Field(..., min_length=2, max_length=100, description="Санат атауы (қазақша)")
    name_ru: str = Field(..., min_length=2, max_length=100, description="Санат атауы (орысша)")
    description_kk: str | None = Field(None, max_length=400)
    description_ru: str | None = Field(None, max_length=400)


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name_kk: str | None = Field(None, min_length=2, max_length=100)
    name_ru: str | None = Field(None, min_length=2, max_length=100)
    description_kk: str | None = Field(None, max_length=400)
    description_ru: str | None = Field(None, max_length=400)


class CategoryRead(CategoryBase):
    id: int

    model_config = {"from_attributes": True}


class DrinkBase(BaseModel):
    name_kk: str = Field(..., min_length=2, max_length=150, description="Сусын атауы (қазақша)")
    name_ru: str = Field(..., min_length=2, max_length=150, description="Сусын атауы (орысша)")
    description_kk: str = Field(..., min_length=5, max_length=1000, description="Сипаттамасы (қазақша)")
    description_ru: str = Field(..., min_length=5, max_length=1000, description="Описание (на русском)")
    volume_ml: int = Field(..., ge=10, le=5000, description="Бір порция көлемі (мл)")
    hydration_factor: float = Field(1.0, ge=0.2, le=1.5, description="Гидратация коэффициенті")
    calories_kcal: int = Field(0, ge=0, le=2000, description="Калориясы (ккал)")
    price_kzt: float = Field(0.0, ge=0.0, le=100000.0, description="Шартты бағасы / құны (тг)")
    image_icon: str = Field("💧", min_length=1, max_length=30)
    category_id: int = Field(..., gt=0, description="Санат ID-і")


class DrinkCreate(DrinkBase):
    pass


class DrinkUpdate(BaseModel):
    name_kk: str | None = Field(None, min_length=2, max_length=150)
    name_ru: str | None = Field(None, min_length=2, max_length=150)
    description_kk: str | None = Field(None, min_length=5, max_length=1000)
    description_ru: str | None = Field(None, min_length=5, max_length=1000)
    volume_ml: int | None = Field(None, ge=10, le=5000)
    hydration_factor: float | None = Field(None, ge=0.2, le=1.5)
    calories_kcal: int | None = Field(None, ge=0, le=2000)
    price_kzt: float | None = Field(None, ge=0.0, le=100000.0)
    image_icon: str | None = Field(None, min_length=1, max_length=30)
    category_id: int | None = Field(None, gt=0)


class DrinkRead(DrinkBase):
    id: int
    created_at: datetime
    category: CategoryRead | None = None
    avg_rating: float = 0.0
    reviews_count: int = 0

    model_config = {"from_attributes": True}


class ReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5, description="Баға (1-ден 5-ке дейін)")
    comment: str = Field(..., min_length=2, max_length=600, description="Пікір мәтіні")


class ReviewRead(BaseModel):
    id: int
    user_id: int
    user_name: str
    drink_id: int
    rating: int
    comment: str
    created_at: datetime

    model_config = {"from_attributes": True}
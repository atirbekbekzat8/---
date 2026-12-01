from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class UserBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120, description="Пайдаланушының толық аты-жөні")
    email: EmailStr = Field(..., description="Электрондық пошта")
    weight_kg: float = Field(65.0, ge=20.0, le=300.0, description="Дене салмағы (кг)")
    activity_level: Literal["low", "medium", "high"] = Field(
        "medium", description="Физикалық белсенділік деңгейі: low, medium, high"
    )


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=128, description="Құпиясөз (кемінде 6 таңба)")


class UserGoalUpdate(BaseModel):
    weight_kg: float = Field(..., ge=20.0, le=300.0, description="Жаңа салмақ (кг)")
    activity_level: Literal["low", "medium", "high"] = Field(..., description="Белсенділік деңгейі")
    daily_goal_ml: int | None = Field(
        None, ge=500, le=10000, description="Қолмен көрсетілген күндік норма (мл); берілмесе автоматты есептеледі"
    )


class UserRead(UserBase):
    id: int
    role: str
    daily_goal_ml: int
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
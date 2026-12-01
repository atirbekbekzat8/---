from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.user import TokenResponse, UserCreate, UserGoalUpdate, UserRead
from app.security import (
    calculate_daily_water_goal,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Аутентификация және Профиль"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Бұл электрондық поштамен пайдаланушы тіркелген.",
        )

    goal_ml = calculate_daily_water_goal(payload.weight_kg, payload.activity_level)
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        role="user",
        weight_kg=payload.weight_kg,
        activity_level=payload.activity_level,
        daily_goal_ml=goal_ml,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/token", response_model=TokenResponse)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username.lower().strip()).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email немесе құпиясөз қате.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=access_token, user=user)


@router.get("/me", response_model=UserRead)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/goal", response_model=UserRead)
def update_water_goal(
    payload: UserGoalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.weight_kg = payload.weight_kg
    current_user.activity_level = payload.activity_level
    if payload.daily_goal_ml is not None:
        current_user.daily_goal_ml = payload.daily_goal_ml
    else:
        current_user.daily_goal_ml = calculate_daily_water_goal(
            payload.weight_kg, payload.activity_level
        )
    db.commit()
    db.refresh(current_user)
    return current_user
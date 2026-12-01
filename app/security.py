import os
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session
from werkzeug.security import check_password_hash, generate_password_hash

from app.database import get_db
from app.models.user import User

SECRET_KEY = os.getenv("HYDROTRACK_SECRET_KEY", "hydrotrack-isk241-var41-secret-key-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 120

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256")


def verify_password(plain_password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, plain_password)


def calculate_daily_water_goal(weight_kg: float, activity_level: str) -> int:
    """Салмақ (кг) мен белсенділікке байланысты тәуліктік су нормасын (мл) есептеу."""
    base_ml = weight_kg * 33.0
    multipliers = {"low": 0.95, "medium": 1.0, "high": 1.2}
    factor = multipliers.get(activity_level, 1.0)
    goal = int(round((base_ml * factor) / 50.0) * 50)
    return max(1000, min(6000, goal))


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None


def get_optional_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Bearer JWT токені немесе Session/Cookie арқылы ағымдағы қолданушыны алу."""
    user_id: int | None = None

    if token:
        payload = decode_token(token)
        if payload and payload.get("sub"):
            try:
                user_id = int(payload["sub"])
            except (ValueError, TypeError):
                user_id = None

    if user_id is None:
        cookie_token = request.cookies.get("access_token")
        if cookie_token:
            payload = decode_token(cookie_token)
            if payload and payload.get("sub"):
                try:
                    user_id = int(payload["sub"])
                except (ValueError, TypeError):
                    user_id = None

    if user_id is None and "session" in request.scope:
        sess_uid = request.session.get("user_id")
        if sess_uid is not None:
            try:
                user_id = int(sess_uid)
            except (ValueError, TypeError):
                user_id = None

    if user_id is None:
        return None

    return db.query(User).filter(User.id == user_id).first()


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Аутентификация қажет. Жүйеге кіріңіз немесе JWT токен көрсетіңіз.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Бұл әрекет тек «admin» рөлі бар пайдаланушыларға рұқсат етілген.",
        )
    return current_user
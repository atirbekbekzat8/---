from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.drink import Category, Drink, Review, WishlistItem
from app.models.user import User
from app.schemas.drink import (
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    DrinkCreate,
    DrinkRead,
    DrinkUpdate,
    ReviewCreate,
    ReviewRead,
)
from app.security import get_current_user, require_admin

router = APIRouter(prefix="/api", tags=["Каталог, Санаттар, Пікірлер және Таңдаулылар"])


def _serialize_drink(drink: Drink, db: Session) -> DrinkRead:
    stats = (
        db.query(
            func.coalesce(func.avg(Review.rating), 0.0),
            func.count(Review.id),
        )
        .filter(Review.drink_id == drink.id)
        .one()
    )
    avg_rating = round(float(stats[0] or 0.0), 1)
    reviews_count = int(stats[1] or 0)
    return DrinkRead(
        id=drink.id,
        name_kk=drink.name_kk,
        name_ru=drink.name_ru,
        description_kk=drink.description_kk,
        description_ru=drink.description_ru,
        volume_ml=drink.volume_ml,
        hydration_factor=drink.hydration_factor,
        calories_kcal=drink.calories_kcal,
        price_kzt=drink.price_kzt,
        image_icon=drink.image_icon,
        category_id=drink.category_id,
        created_at=drink.created_at,
        category=drink.category,
        avg_rating=avg_rating,
        reviews_count=reviews_count,
    )


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)):
    return db.query(Category).order_by(Category.id.asc()).all()


@router.post(
    "/categories",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    exists = (
        db.query(Category)
        .filter(or_(Category.name_kk == payload.name_kk, Category.name_ru == payload.name_ru))
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="Мұндай санат бұрыннан бар.")
    cat = Category(**payload.model_dump())
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.put(
    "/categories/{category_id}",
    response_model=CategoryRead,
    dependencies=[Depends(require_admin)],
)
def update_category(category_id: int, payload: CategoryUpdate, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Санат табылмады.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cat, k, v)
    db.commit()
    db.refresh(cat)
    return cat


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Санат табылмады.")
    db.delete(cat)
    db.commit()
    return None


@router.get("/drinks", response_model=dict)
def list_drinks(
    q: str | None = Query(None, description="Атауы немесе сипаттамасы бойынша іздеу"),
    category_id: int | None = Query(None, gt=0, description="Санат ID-і бойынша сүзгі"),
    min_volume: int | None = Query(None, ge=0, description="Ең аз көлем (мл)"),
    max_volume: int | None = Query(None, le=10000, description="Ең көп көлем (мл)"),
    min_price: float | None = Query(None, ge=0, description="Ең төменгі құны"),
    max_price: float | None = Query(None, ge=0, description="Ең жоғарғы құны"),
    sort_by: str = Query("id", pattern="^(id|volume_ml|price_kzt|name_kk)$"),
    order: str = Query("asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1, description="Бет нөмірі"),
    page_size: int = Query(6, ge=1, le=50, description="Бір беттегі элемент саны"),
    db: Session = Depends(get_db),
):
    query = db.query(Drink)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Drink.name_kk.ilike(pattern),
                Drink.name_ru.ilike(pattern),
                Drink.description_kk.ilike(pattern),
                Drink.description_ru.ilike(pattern),
            )
        )
    if category_id is not None:
        query = query.filter(Drink.category_id == category_id)
    if min_volume is not None:
        query = query.filter(Drink.volume_ml >= min_volume)
    if max_volume is not None:
        query = query.filter(Drink.volume_ml <= max_volume)
    if min_price is not None:
        query = query.filter(Drink.price_kzt >= min_price)
    if max_price is not None:
        query = query.filter(Drink.price_kzt <= max_price)

    total = query.count()
    sort_col = getattr(Drink, sort_by, Drink.id)
    query = query.order_by(desc(sort_col) if order == "desc" else asc(sort_col))

    items_db = query.offset((page - 1) * page_size).limit(page_size).all()
    items = [_serialize_drink(d, db) for d in items_db]
    total_pages = max(1, (total + page_size - 1) // page_size)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get("/drinks/{drink_id}", response_model=DrinkRead)
def get_drink(drink_id: int, db: Session = Depends(get_db)):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")
    return _serialize_drink(drink, db)


@router.post(
    "/drinks",
    response_model=DrinkRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
def create_drink(payload: DrinkCreate, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == payload.category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Көрсетілген санат табылмады.")
    drink = Drink(**payload.model_dump())
    db.add(drink)
    db.commit()
    db.refresh(drink)
    return _serialize_drink(drink, db)


@router.put(
    "/drinks/{drink_id}",
    response_model=DrinkRead,
    dependencies=[Depends(require_admin)],
)
def update_drink(drink_id: int, payload: DrinkUpdate, db: Session = Depends(get_db)):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")

    data = payload.model_dump(exclude_unset=True)
    if "category_id" in data:
        cat = db.query(Category).filter(Category.id == data["category_id"]).first()
        if not cat:
            raise HTTPException(status_code=404, detail="Көрсетілген санат табылмады.")

    for k, v in data.items():
        setattr(drink, k, v)
    db.commit()
    db.refresh(drink)
    return _serialize_drink(drink, db)


@router.delete(
    "/drinks/{drink_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
def delete_drink(drink_id: int, db: Session = Depends(get_db)):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")
    db.delete(drink)
    db.commit()
    return None


@router.get("/drinks/{drink_id}/reviews", response_model=list[ReviewRead])
def list_drink_reviews(drink_id: int, db: Session = Depends(get_db)):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")
    rows = (
        db.query(Review, User.full_name)
        .join(User, Review.user_id == User.id)
        .filter(Review.drink_id == drink_id)
        .order_by(Review.created_at.desc())
        .all()
    )
    return [
        ReviewRead(
            id=rev.id,
            user_id=rev.user_id,
            user_name=full_name,
            drink_id=rev.drink_id,
            rating=rev.rating,
            comment=rev.comment,
            created_at=rev.created_at,
        )
        for rev, full_name in rows
    ]


@router.post("/drinks/{drink_id}/reviews", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def add_drink_review(
    drink_id: int,
    payload: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")
    rev = Review(
        user_id=current_user.id,
        drink_id=drink_id,
        rating=payload.rating,
        comment=payload.comment.strip(),
    )
    db.add(rev)
    db.commit()
    db.refresh(rev)
    return ReviewRead(
        id=rev.id,
        user_id=rev.user_id,
        user_name=current_user.full_name,
        drink_id=rev.drink_id,
        rating=rev.rating,
        comment=rev.comment,
        created_at=rev.created_at,
    )


@router.post("/wishlist/{drink_id}/toggle")
def toggle_wishlist(
    drink_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")

    item = (
        db.query(WishlistItem)
        .filter(WishlistItem.user_id == current_user.id, WishlistItem.drink_id == drink_id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
        return {"drink_id": drink_id, "in_wishlist": False}

    new_item = WishlistItem(user_id=current_user.id, drink_id=drink_id)
    db.add(new_item)
    db.commit()
    return {"drink_id": drink_id, "in_wishlist": True}
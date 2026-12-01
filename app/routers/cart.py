from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.drink import Drink
from app.models.intake import CartItem
from app.models.user import User
from app.schemas.intake import CartItemAdd, CartItemRead, CartItemUpdate, CartSummary
from app.security import get_current_user

router = APIRouter(prefix="/api/cart", tags=["Күндік су жоспары (Себет)"])


def build_cart_summary(user_id: int, db: Session) -> CartSummary:
    rows = (
        db.query(CartItem, Drink)
        .join(Drink, CartItem.drink_id == Drink.id)
        .filter(CartItem.user_id == user_id)
        .order_by(CartItem.id.asc())
        .all()
    )

    items: list[CartItemRead] = []
    total_items = 0
    total_volume_ml = 0
    total_effective_ml = 0
    total_calories = 0
    total_price = 0.0

    for cart_item, drink in rows:
        sub_ml = drink.volume_ml * cart_item.quantity
        sub_eff = int(round(sub_ml * drink.hydration_factor))
        sub_cal = drink.calories_kcal * cart_item.quantity
        sub_price = round(drink.price_kzt * cart_item.quantity, 2)

        items.append(
            CartItemRead(
                id=cart_item.id,
                drink_id=drink.id,
                drink_name_kk=drink.name_kk,
                drink_name_ru=drink.name_ru,
                volume_ml=drink.volume_ml,
                hydration_factor=drink.hydration_factor,
                price_kzt=drink.price_kzt,
                image_icon=drink.image_icon,
                quantity=cart_item.quantity,
                subtotal_ml=sub_ml,
                subtotal_effective_ml=sub_eff,
                subtotal_price=sub_price,
            )
        )
        total_items += cart_item.quantity
        total_volume_ml += sub_ml
        total_effective_ml += sub_eff
        total_calories += sub_cal
        total_price = round(total_price + sub_price, 2)

    return CartSummary(
        items=items,
        total_items=total_items,
        total_volume_ml=total_volume_ml,
        total_effective_ml=total_effective_ml,
        total_calories=total_calories,
        total_price=total_price,
    )


@router.get("", response_model=CartSummary)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_cart_summary(current_user.id, db)


@router.post("/items", response_model=CartSummary, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    payload: CartItemAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    drink = db.query(Drink).filter(Drink.id == payload.drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")

    existing = (
        db.query(CartItem)
        .filter(CartItem.user_id == current_user.id, CartItem.drink_id == payload.drink_id)
        .first()
    )
    if existing:
        existing.quantity = min(50, existing.quantity + payload.quantity)
    else:
        db.add(
            CartItem(
                user_id=current_user.id,
                drink_id=payload.drink_id,
                quantity=payload.quantity,
            )
        )
    db.commit()
    return build_cart_summary(current_user.id, db)


@router.patch("/items/{item_id}", response_model=CartSummary)
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Себеттегі жазба табылмады.")
    item.quantity = payload.quantity
    db.commit()
    return build_cart_summary(current_user.id, db)


@router.delete("/items/{item_id}", response_model=CartSummary)
def remove_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Себеттегі жазба табылмады.")
    db.delete(item)
    db.commit()
    return build_cart_summary(current_user.id, db)
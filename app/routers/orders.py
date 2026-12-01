from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.intake import CartItem, IntakeOrder, IntakeOrderItem
from app.models.user import User
from app.routers.cart import build_cart_summary
from app.schemas.intake import IntakeOrderCreate, IntakeOrderRead
from app.security import get_current_user

router = APIRouter(prefix="/api/orders", tags=["Күндік су тұтынуды бекіту (Тапсырыстар)"])


@router.post("", response_model=IntakeOrderRead, status_code=status.HTTP_201_CREATED)
def create_intake_order(
    payload: IntakeOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    summary = build_cart_summary(current_user.id, db)
    if not summary.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Себет бос. Алдымен кемінде бір сусын қосыңыз.",
        )

    order = IntakeOrder(
        user_id=current_user.id,
        total_volume_ml=summary.total_volume_ml,
        effective_hydration_ml=summary.total_effective_ml,
        total_calories=summary.total_calories,
        note=(payload.note.strip() if payload.note else None),
        status="completed",
    )
    db.add(order)
    db.flush()

    for c_item in summary.items:
        db.add(
            IntakeOrderItem(
                order_id=order.id,
                drink_id=c_item.drink_id,
                drink_name_snapshot=c_item.drink_name_kk,
                quantity=c_item.quantity,
                volume_ml_each=c_item.volume_ml,
                subtotal_ml=c_item.subtotal_ml,
                hydration_factor=c_item.hydration_factor,
            )
        )

    db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()
    db.commit()
    db.refresh(order)
    return order


@router.get("", response_model=list[IntakeOrderRead])
def list_my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(IntakeOrder)
        .filter(IntakeOrder.user_id == current_user.id)
        .order_by(IntakeOrder.created_at.desc())
        .all()
    )


@router.get("/{order_id}", response_model=IntakeOrderRead)
def get_order_detail(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(IntakeOrder).filter(IntakeOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Жазба табылмады.")
    if order.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Бұл жазбаны қарауға құқығыңыз жоқ.")
    return order
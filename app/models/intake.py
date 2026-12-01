from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class CartItem(Base):
    """Пайдаланушының күндік су жоспары (Себет)."""
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_id", "drink_id", name="uq_cart_user_drink"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    drink_id = Column(Integer, ForeignKey("drinks.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)  # Порция (стақан/бөтелке) саны

    user = relationship("User", back_populates="cart_items")
    drink = relationship("Drink", back_populates="cart_items")


class IntakeOrder(Base):
    """Бекітілген күндік су тұтыну жазбасы (Тапсырыс / Есеп)."""
    __tablename__ = "intake_orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    total_volume_ml = Column(Integer, nullable=False)      # Жалпы ішілген көлем (мл)
    effective_hydration_ml = Column(Integer, nullable=False)  # Тиімді гидратация (мл)
    total_calories = Column(Integer, default=0, nullable=False)
    note = Column(String(255), nullable=True)              # Мысалы: "Таңғы және күндізгі норма"
    status = Column(String(30), default="completed", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="orders")
    items = relationship("IntakeOrderItem", back_populates="order", cascade="all, delete-orphan")


class IntakeOrderItem(Base):
    """Тапсырыс құрамындағы әрбір сусын жазбасы."""
    __tablename__ = "intake_order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("intake_orders.id", ondelete="CASCADE"), nullable=False)
    drink_id = Column(Integer, ForeignKey("drinks.id", ondelete="SET NULL"), nullable=True)
    drink_name_snapshot = Column(String(150), nullable=False)
    quantity = Column(Integer, nullable=False)
    volume_ml_each = Column(Integer, nullable=False)
    subtotal_ml = Column(Integer, nullable=False)
    hydration_factor = Column(Float, default=1.0, nullable=False)

    order = relationship("IntakeOrder", back_populates="items")
    drink = relationship("Drink")
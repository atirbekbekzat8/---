from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name_kk = Column(String(100), unique=True, nullable=False)
    name_ru = Column(String(100), unique=True, nullable=False)
    description_kk = Column(Text, nullable=True)
    description_ru = Column(Text, nullable=True)

    drinks = relationship("Drink", back_populates="category", cascade="all, delete-orphan")


class Drink(Base):
    __tablename__ = "drinks"

    id = Column(Integer, primary_key=True, index=True)
    name_kk = Column(String(150), nullable=False, index=True)
    name_ru = Column(String(150), nullable=False, index=True)
    description_kk = Column(Text, nullable=False)
    description_ru = Column(Text, nullable=False)

    volume_ml = Column(Integer, nullable=False)            # Бір порция көлемі (мл), мысалы 250 мл
    hydration_factor = Column(Float, default=1.0)          # Гидратация коэффициенті (0.8 - 1.2)
    calories_kcal = Column(Integer, default=0)             # Калориясы (ккал)
    price_kzt = Column(Float, default=0.0)                 # Шартты құны / құндылық ұпайы (сүзгілеу үшін)
    image_icon = Column(String(30), default="💧")          # Визуалды белгіше
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    category = relationship("Category", back_populates="drinks")
    reviews = relationship("Review", back_populates="drink", cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="drink", cascade="all, delete-orphan")
    wishlist_items = relationship("WishlistItem", back_populates="drink", cascade="all, delete-orphan")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    drink_id = Column(Integer, ForeignKey("drinks.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, nullable=False)  # 1..5 жұлдыз
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="reviews")
    drink = relationship("Drink", back_populates="reviews")


class WishlistItem(Base):
    __tablename__ = "wishlist_items"
    __table_args__ = (UniqueConstraint("user_id", "drink_id", name="uq_wishlist_user_drink"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    drink_id = Column(Integer, ForeignKey("drinks.id", ondelete="CASCADE"), nullable=False)

    user = relationship("User", back_populates="wishlist")
    drink = relationship("Drink", back_populates="wishlist_items")
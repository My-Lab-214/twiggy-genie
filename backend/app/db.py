import os
from contextlib import contextmanager
from datetime import datetime, timezone
from sqlalchemy import (Boolean, CheckConstraint, DateTime, Float, ForeignKey,
                        Integer, JSON, Numeric, String, Text, create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Profile(Base):
    __tablename__ = 'profiles'
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), primary_key=True)
    city: Mapped[str] = mapped_column(String(40))
    address: Mapped[str] = mapped_column(String(300))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    diet: Mapped[str] = mapped_column(String(20))
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    budget: Mapped[int] = mapped_column(Numeric(10, 2))
    version: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (CheckConstraint('budget > 0'),)


class Restaurant(Base):
    __tablename__ = 'restaurants'
    id: Mapped[str] = mapped_column(String(4), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(40), index=True)
    cuisine: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    open_hours: Mapped[str] = mapped_column(String(11))
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)


class Dish(Base):
    __tablename__ = 'dishes'
    id: Mapped[str] = mapped_column(String(5), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey('restaurants.id'), index=True)
    name: Mapped[str] = mapped_column(String(200))
    veg_type: Mapped[str] = mapped_column(String(10))
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list] = mapped_column(JSON)
    price: Mapped[int] = mapped_column(Numeric(10, 2))
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)
    __table_args__ = (CheckConstraint('price > 0'), CheckConstraint('spice_level BETWEEN 1 AND 5'))


class Cart(Base):
    __tablename__ = 'carts'
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), primary_key=True)
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey('restaurants.id'))
    version: Mapped[int] = mapped_column(Integer, default=0)
    constraint_version: Mapped[int] = mapped_column(Integer, default=0)
    active_budget: Mapped[int | None] = mapped_column(Numeric(10, 2))
    active_allergens: Mapped[list] = mapped_column(JSON, default=list)
    active_diet: Mapped[str | None] = mapped_column(String(20))


class CartItem(Base):
    __tablename__ = 'cart_items'
    user_id: Mapped[str] = mapped_column(ForeignKey('carts.user_id'), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey('dishes.id'), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)
    __table_args__ = (CheckConstraint('quantity BETWEEN 1 AND 20'),)


class Confirmation(Base):
    __tablename__ = 'confirmations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    cart_version: Mapped[int] = mapped_column(Integer)
    profile_version: Mapped[int] = mapped_column(Integer)
    constraint_version: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Numeric(10, 2))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    high_value_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    genie_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint('total > 0'),)


class Order(Base):
    __tablename__ = 'orders'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey('restaurants.id'))
    total: Mapped[int] = mapped_column(Numeric(10, 2))
    eta_minutes: Mapped[int] = mapped_column(Integer)
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmation_id: Mapped[str] = mapped_column(ForeignKey('confirmations.id'), unique=True)
    __table_args__ = (CheckConstraint('total > 0'),)


class OrderItem(Base):
    __tablename__ = 'order_items'
    order_id: Mapped[str] = mapped_column(ForeignKey('orders.id'), primary_key=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey('dishes.id'), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[int] = mapped_column(Numeric(10, 2))
    __table_args__ = (CheckConstraint('quantity > 0'), CheckConstraint('price > 0'))


class Conversation(Base):
    __tablename__ = 'conversations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    title: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    constraint_version: Mapped[int] = mapped_column(Integer, default=0)
    active_budget: Mapped[int | None] = mapped_column(Numeric(10, 2))
    pending_confirmation_id: Mapped[str | None] = mapped_column(ForeignKey('confirmations.id'))


class ConversationConstraint(Base):
    __tablename__ = 'conversation_constraints'
    conversation_id: Mapped[str] = mapped_column(ForeignKey('conversations.id'), primary_key=True)
    diet: Mapped[str | None] = mapped_column(String(20))
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    budget: Mapped[int | None] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer, default=0)


class Message(Base):
    __tablename__ = 'messages'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey('conversations.id'), index=True)
    role: Mapped[str] = mapped_column(String(12))
    content: Mapped[str] = mapped_column(Text)
    trace: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def get_engine():
    url = os.environ.get('DATABASE_URL', '')
    if not url.startswith('postgresql+psycopg://'):
        raise RuntimeError('DATABASE_URL must use postgresql+psycopg://')
    return create_engine(url, pool_pre_ping=True)


engine = get_engine() if os.environ.get('DATABASE_URL') else None
Session = sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session():
    with Session.begin() as db:
        yield db

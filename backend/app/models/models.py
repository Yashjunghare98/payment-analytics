from datetime import datetime
from sqlalchemy import (Column, Integer, String, Float, DateTime, Boolean,
                        ForeignKey, Index)
from sqlalchemy.orm import relationship
from app.core.database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    transactions = relationship("Transaction", back_populates="user")


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)


class Merchant(Base):
    __tablename__ = "merchants"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"))
    city = Column(String(50))

    category = relationship("Category")


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    merchant_id = Column(Integer, ForeignKey("merchants.id"))
    category_id = Column(Integer, ForeignKey("categories.id"))
    amount = Column(Float, nullable=False)
    txn_time = Column(DateTime, nullable=False, index=True)
    payment_mode = Column(String(20))
    status = Column(String(20))
    city = Column(String(50))
    hour = Column(Integer)
    weekday = Column(Integer)
    is_weekend = Column(Boolean, default=False)

    user = relationship("User", back_populates="transactions")
    merchant = relationship("Merchant")
    category = relationship("Category")

    __table_args__ = (Index("ix_user_time", "user_id", "txn_time"),)


class Budget(Base):
    __tablename__ = "budgets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    category_id = Column(Integer, ForeignKey("categories.id"))
    monthly_limit = Column(Float, nullable=False)


class Anomaly(Base):
    __tablename__ = "anomalies"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), index=True)
    anomaly_score = Column(Float)
    reason = Column(String(255))


class Insight(Base):
    __tablename__ = "insights"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    message = Column(String(500))
    type = Column(String(30))
    created_at = Column(DateTime, default=datetime.utcnow)
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User, Budget, Category
from app.schemas.schemas import BudgetIn
from app.services.analytics import load_df
from app.services.insights import generate_insights, budget_status

router = APIRouter(tags=["Insights & Budgets"])


def _budgets(db: Session, user_id: int) -> dict:
    rows = (db.query(Category.name, Budget.monthly_limit)
            .join(Budget, Budget.category_id == Category.id)
            .filter(Budget.user_id == user_id).all())
    return {name: limit for name, limit in rows}


@router.get("/insights")
def insights(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    df = load_df(db, user.id)
    return generate_insights(df, _budgets(db, user.id))


@router.get("/budgets")
def get_budgets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    df = load_df(db, user.id)
    return budget_status(df, _budgets(db, user.id))


@router.post("/budgets")
def set_budget(body: BudgetIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cat = db.query(Category).filter(Category.name.ilike(body.category)).first()
    if not cat:
        raise HTTPException(404, f"Unknown category '{body.category}'")
    b = db.query(Budget).filter(Budget.user_id == user.id, Budget.category_id == cat.id).first()
    if b:
        b.monthly_limit = body.monthly_limit
    else:
        db.add(Budget(user_id=user.id, category_id=cat.id, monthly_limit=body.monthly_limit))
    db.commit()
    return {"category": cat.name, "monthly_limit": body.monthly_limit}
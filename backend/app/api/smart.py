from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.insights import _budgets
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.services.analytics import load_df
from app.services.smart import health_score, next_month_outlook, category_averages

router = APIRouter(prefix="/smart", tags=["Smart insights"])


@router.get("/overview")
def overview(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    df = load_df(db, user.id)
    budgets = _budgets(db, user.id)
    return {
        "health": health_score(df, budgets),
        "outlook": next_month_outlook(df, budgets),
        "category_avg": category_averages(df),
    }
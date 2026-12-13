from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.insights import _budgets
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.schemas.schemas import AskIn
from app.services.analytics import load_df
from app.services.assistant import answer

router = APIRouter(prefix="/assistant", tags=["Assistant"])


@router.post("/ask")
def ask(body: AskIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    df = load_df(db, user.id)
    if df.empty:
        return {"answer": "You have no transactions yet. Upload a CSV first.", "mode": "rules", "used": []}
    return answer(body.question, df, _budgets(db, user.id), user.id)
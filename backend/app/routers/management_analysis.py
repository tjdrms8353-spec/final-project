from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..services.management_analysis import build_management_analysis

router = APIRouter(prefix="/api/management-analysis", tags=["management analysis"])


@router.get("/summary")
def summary(as_of: date | None = None, include_external: bool = True, refresh: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.company_id:
        raise HTTPException(400, "활성 기업이 없습니다.")
    try:
        return build_management_analysis(db, user, as_of.isoformat() if as_of else None, include_external, refresh)
    except FileNotFoundError as exc:
        raise HTTPException(503, "ERP 시연 데이터가 없습니다.") from exc
    except ValueError as exc:
        raise HTTPException(503, "원천 데이터 계산에 실패했습니다.") from exc

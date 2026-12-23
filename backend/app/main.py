from typing import Annotated

from fastapi import Depends, FastAPI
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_session

app = FastAPI(title="sumika API")


class Health(BaseModel):
    database: str


@app.get("/api/health", operation_id="getHealth")
def get_health(session: Annotated[Session, Depends(get_session)]) -> Health:
    """API から DB まで届くかを確かめる。"""
    session.execute(text("SELECT 1"))
    return Health(database="ok")

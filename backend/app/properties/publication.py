"""物件の公開と非公開を切り替える。"""

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.properties.models import Property


def switch_publication(session: Session, chosen: Property, published: bool) -> None:
    if published and not chosen.published:
        # 掲載を始める日時がまだ先でも、公開にしたら、すぐに一覧に出す
        chosen.listed_at = func.least(Property.listed_at, func.now())
    chosen.published = published
    session.commit()

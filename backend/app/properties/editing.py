"""登録が済んだ物件の情報を直す。"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.properties.models import Property
from app.properties.schemas import PropertyInformation
from app.property_categories.company_categories import choose_categories


def save_information(session: Session, chosen: Property, information: PropertyInformation) -> None:
    categories = choose_categories(session, chosen.company_id, information.category_ids)
    # 続けて 2 回送られたときに、同じカテゴリーを二重に付けないように、1 つずつ順に保存する
    session.refresh(chosen, with_for_update=True)
    chosen.categories = list(categories)
    for name, value in information.model_dump(exclude={"overview", "category_ids"}).items():
        setattr(chosen, name, value)
    # JSON の列に入れるので、日付も文字にする
    chosen.overview = information.overview.model_dump(mode="json")
    chosen.updated_at = datetime.now(UTC)
    session.commit()

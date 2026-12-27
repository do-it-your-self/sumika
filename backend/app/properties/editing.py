"""登録が済んだ物件の情報を直す。"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.properties.models import Property
from app.properties.schemas import PropertyInformation


def save_information(session: Session, chosen: Property, information: PropertyInformation) -> None:
    for name, value in information.model_dump(exclude={"overview"}).items():
        setattr(chosen, name, value)
    # JSON の列に入れるので、日付も文字にする
    chosen.overview = information.overview.model_dump(mode="json")
    chosen.updated_at = datetime.now(UTC)
    session.commit()

from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class Company(Base):
    """不動産会社：メールアドレスなどは Cognito にあり、ここには持たない。"""

    __tablename__ = "companies"

    id: Mapped[AutoId]
    cognito_sub: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str] = mapped_column(Text)

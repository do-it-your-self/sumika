from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class User(Base):
    """一般ユーザー：メールアドレスなどは Cognito にあり、ここには持たない。"""

    __tablename__ = "users"

    id: Mapped[AutoId]
    cognito_sub: Mapped[str] = mapped_column(unique=True)

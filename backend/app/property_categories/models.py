from sqlalchemy import BigInteger, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import AutoId, Base


class Category(Base):
    """カテゴリー：会社ごとに持つ。"""

    __tablename__ = "categories"

    id: Mapped[AutoId]
    company_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("companies.id"))
    name: Mapped[str] = mapped_column(Text)


class PropertyCategory(Base):
    """物件に付けたカテゴリー。"""

    __tablename__ = "property_categories"

    property_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("properties.id"), primary_key=True
    )
    category_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("categories.id"), primary_key=True
    )

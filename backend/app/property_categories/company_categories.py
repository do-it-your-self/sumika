"""会社のカテゴリーを探す、作る。DB の制約では防げない食い違いは、ここで断る。"""

from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.property_categories.models import Category


def find_categories(session: Session, company: Company) -> Sequence[Category]:
    """作った順に返す。"""
    return session.scalars(
        select(Category).where(Category.company_id == company.id).order_by(Category.id)
    ).all()


def create_category(session: Session, company: Company, name: str) -> Category:
    # 同時に送られても、同じ名前が 2 つできないように、会社に鍵をかけてから確かめる
    session.refresh(company, with_for_update=True)
    same_name = select(Category.id).where(Category.company_id == company.id, Category.name == name)
    if session.scalar(same_name) is not None:
        raise HTTPException(409, f"「{name}」は、もうあります")
    created = Category(company_id=company.id, name=name)
    session.add(created)
    session.commit()
    return created


def choose_categories(
    session: Session, company_id: int, category_ids: list[int]
) -> Sequence[Category]:
    """その会社のカテゴリーから選ぶ。ほかの会社のものは、無いものとして断る。"""
    chosen = session.scalars(
        select(Category)
        .where(Category.id.in_(category_ids), Category.company_id == company_id)
        .order_by(Category.id)
    ).all()
    if len(chosen) < len(set(category_ids)):
        raise HTTPException(404, "選んだカテゴリーが見つかりません。画面を読み込み直してください")
    return chosen

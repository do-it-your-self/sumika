"""スキャンの持ち主。最初に物件に付けた会社のものになり、ほかの会社は使えなくなる。"""

from sqlalchemy import ColumnElement, or_

from app.companies.models import Company
from app.scans.models import Scan


def is_available_to(company: Company) -> ColumnElement[bool]:
    """その会社が物件に付けられるスキャンだけに絞る条件。"""
    return or_(Scan.company_id.is_(None), Scan.company_id == company.id)

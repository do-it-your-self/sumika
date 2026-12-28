"""内見用の URL を発行し、無効にする。"""

import secrets
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.properties.models import Property
from app.viewing_links.models import ViewingLink


def issue_link(session: Session, chosen: Property) -> ViewingLink:
    link = ViewingLink(
        property_id=chosen.id,
        # パスワードは 4 桁で、間違えた回数も数えないので、URL のほうを推測できないようにする
        token=secrets.token_urlsafe(32),
        password=f"{secrets.randbelow(10_000):04}",
        created_at=datetime.now(UTC),
    )
    session.add(link)
    session.commit()
    return link


def disable_link(session: Session, link: ViewingLink) -> None:
    if link.disabled_at is None:
        link.disabled_at = datetime.now(UTC)
        session.commit()

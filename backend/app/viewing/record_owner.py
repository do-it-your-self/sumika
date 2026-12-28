"""会話やメモ、問い合わせの持ち主。

ログインした人のものは、その人だけのもの。
内見用の URL から開いた人は、だれかを見分けられないので、同じ URL の人みんなのものにする。
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends
from sqlalchemy import ColumnElement, and_

from app.database import DatabaseSession
from app.users.current_user import find_or_create_user
from app.viewing.viewer import CurrentViewer
from app.viewing_links.models import ViewingLink

if TYPE_CHECKING:
    from app.conversations.models import Conversation
    from app.inquiries.models import Inquiry
    from app.memos.models import Memo


@dataclass(frozen=True)
class RecordOwner:
    """どちらか片方だけが入る。"""

    user_id: int | None = None
    viewing_link_id: int | None = None

    def owns(
        self, record: "type[Conversation] | type[Memo] | type[Inquiry]"
    ) -> ColumnElement[bool]:
        """持ち主のものだけに絞る条件。"""
        return and_(record.user_id == self.user_id, record.viewing_link_id == self.viewing_link_id)


def find_record_owner(viewer: CurrentViewer, session: DatabaseSession) -> RecordOwner:
    if isinstance(viewer, ViewingLink):
        return RecordOwner(viewing_link_id=viewer.id)
    # 会社の人も、物件を見て試したときの記録を持てるように、役では分けない
    return RecordOwner(user_id=find_or_create_user(viewer["sub"], session).id)


CurrentRecordOwner = Annotated[RecordOwner, Depends(find_record_owner)]

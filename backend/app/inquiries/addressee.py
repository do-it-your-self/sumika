"""1 つの物件に何人も問い合わせたときに、返信がだれに届くか。"""

from collections.abc import Sequence

from app.inquiries.models import Inquiry


def can_be_read(inquiry: Inquiry) -> bool:
    """無効にした内見用の URL の人は、返信を読めない。"""
    link = inquiry.viewing_link
    return link is None or link.disabled_at is None


def find_unanswered(inquiries: Sequence[Inquiry]) -> list[Inquiry]:
    """返信を読める人のうち、最後の文にまだ返信していないもの。"""
    return [
        inquiry
        for inquiry in inquiries
        if can_be_read(inquiry) and inquiry.messages[-1].sender == "viewer"
    ]


def latest_received(inquiries: Sequence[Inquiry]) -> int:
    """内見している人から最後に届いた文の ID。"""
    return max(
        message.id
        for inquiry in inquiries
        for message in inquiry.messages
        if message.sender == "viewer"
    )


def choose_addressee(inquiries: Sequence[Inquiry]) -> Inquiry | None:
    """まだ返信していない人がいれば、その中で最後に送った人。いなければ、最後に送った人。"""
    candidates = find_unanswered(inquiries) or [
        inquiry for inquiry in inquiries if can_be_read(inquiry)
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda inquiry: latest_received([inquiry]))

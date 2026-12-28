"""内見している人：ログインした人か、内見用の URL から開いた人。

URL から開いた人を通すのは、ここの CurrentViewer を使う API だけ。
ほかの API は verify_access_token を使うので、URL から開いた人には 401 を返す。
"""

from typing import Annotated, Any

from fastapi import Depends, Request

from app.authentication.access_token import BearerCredentials, verify_access_token
from app.database import DatabaseSession
from app.viewing_links.models import ViewingLink
from app.viewing_links.opened_link import is_link_credential, verify_link

# ログインした人はアクセストークンの中身、URL から開いた人は、その URL
Viewer = dict[str, Any] | ViewingLink


def find_viewer(
    credentials: BearerCredentials, request: Request, session: DatabaseSession
) -> Viewer:
    if credentials is not None and is_link_credential(credentials.credentials):
        return verify_link(credentials.credentials, session)
    return verify_access_token(credentials, request, session)


# 内見している人。ログインも、使える URL も無ければ、401 か 404 を返す
CurrentViewer = Annotated[Viewer, Depends(find_viewer)]

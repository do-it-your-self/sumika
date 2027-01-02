from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from app.authentication.access_token import verify_access_token
from app.chat.router import router as chat_router
from app.companies.router import router as companies_router
from app.conversations.router import router as conversations_router
from app.database import DatabaseSession, engine
from app.errors import (
    UNAUTHORIZED,
    report_invalid_input,
    report_unencodable_text,
    report_validation_error,
)
from app.facts.router import router as facts_router
from app.floor_plans.router import company_router as company_floor_plans_router
from app.floor_plans.router import viewing_router as house_floor_plans_router
from app.floors.router import router as floors_router
from app.image_editing.router import router as image_editing_router
from app.inquiries.router import company_router as company_inquiries_router
from app.inquiries.router import viewing_router as viewing_inquiries_router
from app.kinds.router import router as kinds_router
from app.kinds.sync import sync_kinds
from app.memos.router import router as memos_router
from app.objects.router import router as objects_router
from app.photos.router import router as photos_router
from app.properties.router import router as properties_router
from app.property_categories.router import router as categories_router
from app.property_documents.router import router as property_documents_router
from app.property_images.router import company_router as company_images_router
from app.property_images.router import viewing_router as images_router
from app.rooms.router import company_router as company_rooms_router
from app.rooms.router import viewing_router as house_rooms_router
from app.scans.router import router as scans_router
from app.scene.router import router as scene_router
from app.security_notes.router import router as security_notes_router
from app.users.router import router as users_router
from app.viewing.router import router as viewing_router
from app.viewing.viewer import find_viewer
from app.viewing_links.router import company_router as company_viewing_links_router
from app.viewing_links.router import visitor_router as opened_viewing_link_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """起動するたびに、種類の一覧の正本を DB に反映する。"""
    with Session(engine) as session:
        sync_kinds(session)
        session.commit()
    yield


app = FastAPI(title="sumika API", lifespan=lifespan)
app.add_exception_handler(RequestValidationError, report_validation_error)
app.add_exception_handler(DataError, report_invalid_input)
app.add_exception_handler(UnicodeEncodeError, report_unencodable_text)

# 家のデータは、ログインした人と、内見用の URL から開いた人だけが使える
house_data = APIRouter(prefix="/api", dependencies=[Depends(find_viewer)], responses=UNAUTHORIZED)
house_data.include_router(scans_router)
house_data.include_router(objects_router)
house_data.include_router(photos_router)
house_data.include_router(scene_router)
house_data.include_router(facts_router)

app.include_router(house_data)
app.include_router(
    kinds_router,
    prefix="/api",
    dependencies=[Depends(verify_access_token)],
    responses=UNAUTHORIZED,
)
app.include_router(users_router, prefix="/api")
app.include_router(companies_router, prefix="/api")
app.include_router(properties_router, prefix="/api")
app.include_router(categories_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(image_editing_router, prefix="/api")
app.include_router(conversations_router, prefix="/api")
app.include_router(viewing_router, prefix="/api")
app.include_router(property_documents_router, prefix="/api")
app.include_router(images_router, prefix="/api")
app.include_router(company_images_router, prefix="/api")
app.include_router(memos_router, prefix="/api")
app.include_router(house_rooms_router, prefix="/api")
app.include_router(company_rooms_router, prefix="/api")
app.include_router(house_floor_plans_router, prefix="/api")
app.include_router(floors_router, prefix="/api")
app.include_router(company_floor_plans_router, prefix="/api")
app.include_router(security_notes_router, prefix="/api")
app.include_router(opened_viewing_link_router, prefix="/api")
app.include_router(company_viewing_links_router, prefix="/api")
app.include_router(viewing_inquiries_router, prefix="/api")
app.include_router(company_inquiries_router, prefix="/api")


class Health(BaseModel):
    database: str


@app.get("/api/health", operation_id="getHealth")
def get_health(session: DatabaseSession) -> Health:
    """API から DB まで届くかを確かめる。"""
    session.execute(text("SELECT 1"))
    return Health(database="ok")

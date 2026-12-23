from fastapi import APIRouter

from app.database import DatabaseSession
from app.errors import NOT_FOUND
from app.scans.lookup import RequestedScan
from app.scene.scene_facts import describe_scene
from app.scene.schemas import SceneFacts

router = APIRouter()


@router.get("/scans/{key}/scene-facts", operation_id="getSceneFacts", responses=NOT_FOUND)
def get_scene_facts(scan: RequestedScan, session: DatabaseSession) -> SceneFacts:
    """スキャンの採用中の値、床の段、窓とドアとその関係を、1 つの文書で返す。"""
    return describe_scene(session, scan)

from logging.config import fileConfig

from alembic import context

# Base にテーブルを登録するために読み込む
import app.companies.models
import app.conversations.models
import app.facts.models
import app.floor_plans.models
import app.inquiries.models
import app.kinds.models
import app.memos.models
import app.objects.models
import app.photos.models
import app.properties.models
import app.property_categories.models
import app.property_documents.models
import app.rooms.models
import app.scans.models
import app.scene.models
import app.security_notes.models
import app.users.models
import app.viewing_links.models  # noqa: F401
from app.database import Base, engine

fileConfig(context.config.config_file_name)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()

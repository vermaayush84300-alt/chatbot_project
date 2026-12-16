import logging
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api.chief_of_staff import router as chief_of_staff_router
from app.api.chat import router as chat_router
from app.api.ai_gateway import router as ai_gateway_router
from app.api.workspaces import router as workspaces_router
from app.execution.api.execution_routes import router as execution_router
from app.memory.api.memory_routes import router as memory_router
from app.integrations.api.integration_routes import router as integration_router
from app.evaluation.api.evaluation_routes import router as evaluation_router
from app.governance.api.security_routes import router as security_router
from app.ops.api.ops_routes import router as ops_router
from app.config import get_settings
from app.database import crud
from app.database.db import SessionLocal, init_db
from app.models.planning import AgentRecord
from app.models.workspaces import WorkspaceRoomRecord

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with SessionLocal() as db:
        crud.seed_default_agents(db)
        if db.scalar(select(WorkspaceRoomRecord.room_id).limit(1)) is None:
            starter_members = db.scalars(select(AgentRecord.agent_id).order_by(AgentRecord.agent_name).limit(3)).all()
            db.add(WorkspaceRoomRecord(
                room_id="room_studio",
                name="Studio",
                topic="Shared workspace for planning and collaboration.",
                member_agent_ids_json=json.dumps(starter_members),
            ))
            db.commit()
    logger.info("OpenCrewBot 2.0 Module 1 initialized successfully.")
    yield


app = FastAPI(
    title="OpenCrewBot 2.0 — Intelligent Chief of Staff",
    description=(
        "Module 1 standalone planning & orchestration engine. "
        "Parses natural-language instructions, decomposes tasks, assigns capable agents, "
        "validates DAG dependencies, and enforces human-in-the-loop approval."
    ),
    version="2.0.0-module1",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chief_of_staff_router)
app.include_router(chat_router)
app.include_router(ai_gateway_router)
app.include_router(workspaces_router)
app.include_router(execution_router)
app.include_router(memory_router)
app.include_router(integration_router)
app.include_router(evaluation_router)
app.include_router(security_router)
app.include_router(ops_router)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "module": "Module 1 - Intelligent Chief of Staff",
        "docs": "/docs",
        "health": "/api/chief-of-staff/health",
    }

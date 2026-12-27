from backend.app.package_api import router as package_router
from backend.app import evidence_models
from backend.app.evidence_api import router as evidence_router
from backend.app import recovery_models
from backend.app.recovery_api import router as recovery_router
from backend.app.report_api import router as report_router
from backend.app import simulation_models
from backend.app.simulation_api import router as simulation_router
from backend.app import graph_models
from backend.app.graph_api import router as graph_router
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from backend.app import models, dataset_models
from backend.app.api import router
from backend.app.dataset_api import router as dataset_router
from backend.app.database import (
    Base,
    build_engine,
    get_database_url,
)


def create_app(database_url: str | None = None) -> FastAPI:
    engine = build_engine(database_url or get_database_url())

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            Base.metadata.create_all(bind=engine)
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="ExitDrill API",
        description="Business operational resilience platform",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.state.session_factory = sessionmaker(
        bind=engine
    )

    application.include_router(router)
    application.include_router(dataset_router)
    application.include_router(graph_router)
    application.include_router(simulation_router)
    application.include_router(report_router)
    application.include_router(recovery_router)
    application.include_router(evidence_router)
    application.include_router(package_router)

    return application


app = create_app()

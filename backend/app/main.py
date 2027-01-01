from backend.app.audit_api import router as audit_router
from backend.app.audit_middleware import AuditMiddleware
from backend.app.security_event_middleware import SecurityEventMiddleware
from backend.app.security_hardening import (
    LoginRateLimiter,
    SecurityHeadersMiddleware,
    validate_runtime_configuration,
)
from backend.app.security_event_api import router as security_event_router
from backend.app.membership_api import router as membership_router
from fastapi import Depends
from backend.app.authorization import authorize_request
from backend.app import auth_models
from backend.app.auth_api import router as auth_router
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from backend.app.package_api import router as package_router
from backend.app import evidence_models
from backend.app.evidence_api import router as evidence_router
from backend.app import recovery_models
from backend.app.recovery_api import router as recovery_router
from backend.app.report_api import router as report_router
from backend.app.ai_api import router as ai_router
from backend.app import simulation_models
from backend.app.simulation_api import router as simulation_router
from backend.app import graph_models
from backend.app.graph_api import router as graph_router
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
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
    validate_runtime_configuration()

    engine = build_engine(database_url or get_database_url())

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            Base.metadata.create_all(bind=engine)
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        dependencies=[Depends(authorize_request)],
        title="ExitDrill API",
        description="Business operational resilience platform",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.state.session_factory = sessionmaker(
        bind=engine
    )


    @application.exception_handler(RequestValidationError)
    async def validation_errors(
        request: Request,
        exc: RequestValidationError,
    ):
        if request.url.path.startswith("/api/v1/auth/"):
            return JSONResponse(
                status_code=422,
                content={"detail": "Invalid authentication input."},
                headers={"Cache-Control": "no-store"},
            )

        return await request_validation_exception_handler(
            request,
            exc,
        )

    application.include_router(auth_router)

    application.add_middleware(
        AuditMiddleware,
        session_factory=application.state.session_factory,
    )

    application.include_router(audit_router)
    application.include_router(router)
    application.include_router(membership_router)
    application.include_router(dataset_router)
    application.include_router(graph_router)
    application.include_router(simulation_router)
    application.include_router(report_router)
    application.include_router(ai_router)
    application.include_router(recovery_router)
    application.include_router(evidence_router)
    application.include_router(package_router)

    application.add_middleware(
        SecurityEventMiddleware,
        session_factory=application.state.session_factory,
    )

    application.include_router(security_event_router)

    application.state.login_limiter = LoginRateLimiter()

    application.add_middleware(
        SecurityHeadersMiddleware,
    )

    return application


app = create_app()

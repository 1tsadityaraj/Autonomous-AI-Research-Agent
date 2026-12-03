"""FastAPI application factory, lifecycle hooks, CORS, and router registration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, sessionmaker

from app.agents import (
    AgentRuntimeContext,
    build_research_graph,
    create_langgraph_checkpointer,
)
from app.api.routes.agent import AgentWorkflowRunner
from app.api.routes.agent import router as agent_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.health import router as health_router
from app.api.routes.llm import router as llm_router
from app.api.routes.reports import router as reports_router
from app.api.routes.research import router as research_dev_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.sessions import router as sessions_router
from app.api.routes.verification import router as verification_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.db.session import SessionLocal, engine
from app.services.llm import GeminiClient, LLMService
from app.services.reporting import LocalReportStorage, PDFGenerator
from app.services.research import (
    ContentExtractionService,
    SourceManagementService,
    TavilyClientWrapper,
    WebSearchService,
)

logger = get_logger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    session_factory_override: sessionmaker[Session] | None = None,
    llm_service_override: LLMService | None = None,
    search_service_override: WebSearchService | None = None,
    extraction_service_override: ContentExtractionService | None = None,
    force_memory_checkpointer: bool = False,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        session_factory = session_factory_override or SessionLocal
        gemini_client = GeminiClient(cfg)
        tavily_client = TavilyClientWrapper(cfg)

        llm_service = llm_service_override or LLMService(gemini_client)
        search_service = search_service_override or WebSearchService(tavily_client, cfg)
        extraction_service = extraction_service_override or ContentExtractionService(
            tavily_client, cfg
        )
        source_service = SourceManagementService()

        app_instance.state.session_factory = session_factory
        app_instance.state.gemini_client = gemini_client
        app_instance.state.llm_service = llm_service
        app_instance.state.tavily_client = tavily_client
        app_instance.state.search_service = search_service
        app_instance.state.extraction_service = extraction_service
        report_storage = LocalReportStorage(cfg)
        app_instance.state.report_storage = report_storage
        app_instance.state.pdf_generator = PDFGenerator(cfg, storage=report_storage)

        async with create_langgraph_checkpointer(
            cfg, force_memory=force_memory_checkpointer
        ) as checkpointer:
            ctx = AgentRuntimeContext(
                settings=cfg,
                session_factory=session_factory,
                llm_service=llm_service,
                search_service=search_service,
                extraction_service=extraction_service,
                source_service=source_service,
            )
            research_graph = build_research_graph(ctx, checkpointer)
            agent_runner = AgentWorkflowRunner(
                settings=cfg,
                session_factory=session_factory,
                graph=research_graph,
            )
            app_instance.state.checkpointer = checkpointer
            app_instance.state.research_graph = research_graph
            app_instance.state.agent_runner = agent_runner

            logger.info(
                "Starting %s (env=%s, version=%s)",
                cfg.app_name,
                cfg.app_env,
                cfg.app_version,
            )
            try:
                yield
            finally:
                await agent_runner.shutdown()
                await gemini_client.close()
                engine.dispose()
                logger.info("Shut down %s cleanly", cfg.app_name)

    app = FastAPI(
        title="Autonomous AI Research Agent",
        description="Backend API for the Autonomous AI Research Agent platform.",
        version=cfg.app_version,
        debug=cfg.debug,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    register_exception_handlers(app)
    app.include_router(health_router, prefix=cfg.api_v1_prefix)
    app.include_router(sessions_router, prefix=cfg.api_v1_prefix)
    app.include_router(verification_router, prefix=cfg.api_v1_prefix)
    app.include_router(reports_router, prefix=cfg.api_v1_prefix)
    app.include_router(reviews_router, prefix=cfg.api_v1_prefix)
    app.include_router(analytics_router, prefix=cfg.api_v1_prefix)
    if cfg.app_env in {"development", "test"}:
        app.include_router(agent_router, prefix=cfg.api_v1_prefix)
    if cfg.app_env == "development":
        app.include_router(llm_router, prefix=cfg.api_v1_prefix)
        app.include_router(research_dev_router, prefix=cfg.api_v1_prefix)
    return app


app = create_app()

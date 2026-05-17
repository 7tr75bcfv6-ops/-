from contextlib import asynccontextmanager
from typing import Union

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router, websocket_router
from app.config import get_settings
from app.dependencies import init_database
from app.utils.logger import configure_logging, get_logger


settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging(settings.LOG_LEVEL)
    init_database(seed=settings.SEED_DEMO_DATA)
    logger.info("%s backend started in %s mode", settings.APP_NAME, settings.APP_ENV)
    yield
    logger.info("%s backend stopped", settings.APP_NAME)


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    version=settings.APP_VERSION,
    description="智售通 AI数字人售前终端后端服务",
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.include_router(websocket_router)
app.mount(settings.MEDIA_URL_PREFIX, StaticFiles(directory=settings.media_path), name="media")


@app.get("/health", tags=["System"])
async def health_check() -> dict[str, Union[str, bool]]:
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
        "llm_model": settings.DASHSCOPE_MODEL,
        "redis": settings.REDIS_URL,
    }

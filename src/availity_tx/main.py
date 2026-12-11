from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from availity_tx.api.dependencies import get_http_client, get_phi_masker, get_settings
from availity_tx.api.exception_handlers import validation_exception_handler
from availity_tx.api.routers.transactions import router as transactions_router
from availity_tx.core.logger_setup import configure_logging


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    yield
    get_http_client().close()


def create_app() -> FastAPI:
    configure_logging(get_phi_masker(), get_settings().log_level)
    app = FastAPI(title="Availity sandbox transactions", lifespan=lifespan)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.include_router(transactions_router)
    return app

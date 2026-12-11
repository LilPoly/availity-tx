import logging
import sys
from collections.abc import Callable
from typing import Any

from loguru import logger

from availity_tx.core.constants import STDLIB_LOGGERS
from availity_tx.core.intercept_handler import InterceptHandler
from availity_tx.utils.phi_masker import PhiMasker


def make_patcher(masker: PhiMasker) -> Callable[[dict[str, Any]], None]:
    def patch(record: dict[str, Any]) -> None:
        record["message"] = masker.mask(record["message"])

    return patch


def configure_logging(masker: PhiMasker, level: str) -> None:
    """Single loguru sink; every message passes through the PHI masker."""
    logger.remove()
    logger.configure(patcher=make_patcher(masker))
    # diagnose=False: tracebacks must not print variable values (they may hold PHI)
    logger.add(sys.stderr, level=level, backtrace=False, diagnose=False)

    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for name in STDLIB_LOGGERS:
        std_logger = logging.getLogger(name)
        std_logger.handlers = [InterceptHandler()]
        std_logger.propagate = False

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

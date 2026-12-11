import logging

from loguru import logger

from availity_tx.core.logger_setup import configure_logging, make_patcher


def test_mask_hides_registered_values_and_dates(masker):
    with masker.protect("Jane", "MEM123456"):
        masked = masker.mask("jane MEM123456 born 1980-02-03 or 02/03/1980")
    assert masked == "[REDACTED] [REDACTED] born [REDACTED] or [REDACTED]"


def test_protection_ends_with_the_scope(masker):
    with masker.protect("Jane"):
        pass
    assert masker.mask("Jane") == "Jane"


def test_loguru_output_never_contains_phi(masker):
    messages: list[str] = []
    logger.remove()
    logger.configure(patcher=make_patcher(masker))
    logger.add(lambda message: messages.append(str(message)), format="{message}")

    with masker.protect("Jane", "MEM123456"):
        logger.info("lookup for {} member {} born {}", "Jane", "MEM123456", "1980-02-03")

    assert messages == ["lookup for [REDACTED] member [REDACTED] born [REDACTED]\n"]


def test_http_transport_loggers_are_warning(masker, monkeypatch):
    httpx_logger = logging.getLogger("httpx")
    httpcore_logger = logging.getLogger("httpcore")
    monkeypatch.setattr(httpx_logger, "level", logging.ERROR)
    monkeypatch.setattr(httpcore_logger, "level", logging.ERROR)

    configure_logging(masker, "INFO")

    assert httpx_logger.level == logging.WARNING
    assert httpcore_logger.level == logging.WARNING

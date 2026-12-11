from collections.abc import Iterable, Mapping
from typing import Any


def first_value(sources: Iterable[Mapping[str, Any]], *keys: str) -> Any:
    """First truthy value found for any of the keys, scanning sources in order."""
    return next((s[k] for s in sources for k in keys if s.get(k)), None)


def first_item(body: Mapping[str, Any], key: str) -> dict[str, Any]:
    """First dict of a list under `key`, or an empty dict."""
    items = body.get(key)
    return items[0] if isinstance(items, list) and items and isinstance(items[0], dict) else {}

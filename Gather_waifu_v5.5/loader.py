"""هر ماژولی که router یا setup داشته باشد خودش لود می‌شود. فایل جدید را جایی ثبت نکن."""

from __future__ import annotations

import importlib
import logging
import re
from pathlib import Path

log = logging.getLogger("bot.loader")

_ROUTER = re.compile(r"^router\s*=\s*Router\(", re.MULTILINE)
_SETUP = re.compile(r"^def setup\(", re.MULTILINE)
_SKIP_DIRS = {"tests", "venv", ".venv", "__pycache__", "core", "services"}
_SKIP_FILES = {"main.py", "config.py", "loader.py"}
_FIRST = ("modules.wizards.handlers", "modules.panels.handlers")


def load(dp) -> int:
    root = Path(__file__).resolve().parent
    found: list[tuple[str, object]] = []
    setups = []
    for path in sorted(root.rglob("*.py")):
        if path.name in _SKIP_FILES or any(part in _SKIP_DIRS for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        has_router = bool(_ROUTER.search(text))
        has_setup = bool(_SETUP.search(text))
        if not has_router and not has_setup:
            continue
        module_name = ".".join(path.relative_to(root).with_suffix("").parts)
        module = importlib.import_module(module_name)
        if has_setup and hasattr(module, "setup"):
            setups.append(module.setup)
        router = getattr(module, "router", None) if has_router else None
        if router is not None:
            found.append((module_name, router))
        log.info("module %s", module_name)
    for setup in setups:
        setup(dp)
    ordered = sorted(found, key=lambda item: (_FIRST.index(item[0]) if item[0] in _FIRST else 99, item[0]))
    for _name, router in ordered:
        dp.include_router(router)
    return len(ordered)

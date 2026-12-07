"""Shared pytest fixtures for clean Qt widget teardown between tests."""

from __future__ import annotations

import gc
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication


@pytest.fixture(autouse=True)
def _cleanup_qt_widgets() -> Iterator[None]:
    """Close and destroy leftover top-level Qt widgets after each test."""
    yield
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return

    for widget in app.topLevelWidgets():
        widget.close()
        widget.deleteLater()

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    gc.collect()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()

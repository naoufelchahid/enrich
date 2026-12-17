"""Dossiers sans réseau, sans clés personnelles et sans état partagé."""

import socket
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from enrich.storage import Store


@pytest.fixture
def dossier(tmp_path, monkeypatch):
    def interdit(*args, **kwargs):
        raise PermissionError("réseau interdit")

    for target, names in [
        (socket, ("getaddrinfo", "create_connection")),
        (socket.socket, ("connect", "connect_ex", "sendto")),
    ]:
        for name in names:
            monkeypatch.setattr(target, name, interdit)

    def creer():
        return SimpleNamespace(
            store=Store(tmp_path / uuid4().hex / "journal.sqlite"),
            clock=Mock(return_value=1800000000),
            transport=Mock(spec=["submit", "lookup", "observe"]),
        )

    return creer

import socket

import pytest


def test_isolation(dossier):
    a, b = dossier(), dossier()
    assert a.store.path != b.store.path
    a.clock.return_value = 1
    a.transport.submit()
    assert b.clock() != 1 and not b.transport.submit.called
    with pytest.raises(PermissionError):
        socket.create_connection(("example.org", 443))

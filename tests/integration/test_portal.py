import asyncio
import os
from types import SimpleNamespace

import pytest
from dbus_next import MessageType, Variant

from app.adapters.capture import portal
from app.core.session import Turn


class FakeBus:
    unique_name = ":1.42"

    def __init__(self, turn, deny=None, cancel_at=None):
        self.turn = turn
        self.deny = deny
        self.cancel_at = cancel_at
        self.calls = []
        self.disconnected = False
        self.fd = None

    async def connect(self):
        return self

    def add_message_handler(self, handler):
        self.handler = handler

    def remove_message_handler(self, handler):
        self.handler = None

    def disconnect(self):
        self.disconnected = True

    async def call(self, message):
        self.calls.append((message.member, message.path))
        body = []
        fds = []
        if message.member == "GetAll":
            body = [{"version": Variant("u", 5), "AvailableSourceTypes": Variant("u", 1)}]
        if message.member in {"CreateSession", "SelectSources", "Start"}:
            token = message.body[-1]["handle_token"].value
            path = f"/org/freedesktop/portal/desktop/request/1_42/{token}"
            results = {}
            if message.member == "CreateSession":
                results = {"session_handle": Variant("o", "/session/test")}
            if message.member == "Start":
                results = {"streams": Variant("a(ua{sv})", [[123, {}]])}
            if self.cancel_at == message.member:
                self.turn.cancelled.set()
            # Deliberately emit before returning the request method reply.
            if self.deny != "pending":
                self.handler(
                    SimpleNamespace(
                        message_type=MessageType.SIGNAL,
                        interface="org.freedesktop.portal.Request",
                        member="Response",
                        path=path,
                        body=[1 if self.deny == message.member else 0, results],
                    )
                )
            else:
                self.turn.cancelled.set()
            body = [path]
        if message.member == "OpenPipeWireRemote":
            self.fd = os.open("/dev/null", os.O_RDONLY)
            body, fds = [0], [self.fd]
        return SimpleNamespace(message_type=MessageType.METHOD_RETURN, body=body, unix_fds=fds)


def setup(monkeypatch, deny=None, cancel_at=None, reader=None):
    turn = Turn("draw circle in the centre", consented=True)
    bus = FakeBus(turn, deny, cancel_at)
    monkeypatch.setattr(portal, "MessageBus", lambda **_: bus)
    monkeypatch.setattr(
        portal,
        "read_frame",
        reader or (lambda fd, node, turn: portal.Pixels(2, 2, b"\0" * 12, "fake")),
    )
    return turn, bus


def test_capture_requires_consent_before_bus_access(monkeypatch):
    monkeypatch.setattr(portal, "MessageBus", lambda **_: pytest.fail("Bus accessed"))
    with pytest.raises(PermissionError):
        asyncio.run(portal.capture(Turn("Please allow capture")))


def test_success_reads_one_frame_and_closes_fd_and_session(monkeypatch):
    turn, bus = setup(monkeypatch)
    pixels = asyncio.run(portal.capture(turn))
    assert pixels.width == 2
    assert ("Close", "/session/test") in bus.calls
    assert bus.disconnected
    with pytest.raises(OSError):
        os.fstat(bus.fd)


@pytest.mark.parametrize("deny", ["CreateSession", "SelectSources", "Start"])
def test_denial_never_opens_stream(monkeypatch, deny):
    turn, bus = setup(monkeypatch, deny=deny)
    with pytest.raises(PermissionError):
        asyncio.run(portal.capture(turn))
    assert not any(method == "OpenPipeWireRemote" for method, _ in bus.calls)
    assert bus.disconnected
    if deny != "CreateSession":
        assert ("Close", "/session/test") in bus.calls


def test_cancel_immediately_after_create_still_closes_session(monkeypatch):
    turn, bus = setup(monkeypatch, cancel_at="CreateSession")
    with pytest.raises(InterruptedError):
        asyncio.run(portal.capture(turn))
    assert ("Close", "/session/test") in bus.calls


def test_cancel_pending_picker_closes_request(monkeypatch):
    turn, bus = setup(monkeypatch, deny="pending")
    with pytest.raises(InterruptedError):
        asyncio.run(portal.capture(turn))
    assert any(method == "Close" and "/request/" in path for method, path in bus.calls)
    assert bus.disconnected


def test_reader_failure_always_releases_capture(monkeypatch):
    def broken(*_):
        raise RuntimeError("No GStreamer")

    turn, bus = setup(monkeypatch, reader=broken)
    with pytest.raises(RuntimeError, match="No GStreamer"):
        asyncio.run(portal.capture(turn))
    assert ("Close", "/session/test") in bus.calls
    assert bus.disconnected
    with pytest.raises(OSError):
        os.fstat(bus.fd)

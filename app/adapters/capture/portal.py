"""One-turn ScreenCast → PipeWire → in-memory RGB. No capture on import/startup."""

import asyncio
import os
from dataclasses import dataclass
from uuid import uuid4

from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus

from app.core.session import Turn

DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.ScreenCast"


@dataclass(frozen=True)
class Pixels:
    width: int
    height: int
    rgb: bytes
    source_id: str


def packed_rgb(data, width, height, stride, offset):
    """Copy complete RGB rows, refusing layouts that could produce a partial image."""
    if (
        width <= 0
        or height <= 0
        or width * height > 40_000_000
        or stride < width * 3
        or offset < 0
        or offset + (height - 1) * stride + width * 3 > len(data)
    ):
        raise RuntimeError("Captured frame layout is unsupported. Share again.")
    return b"".join(
        bytes(data[offset + row * stride : offset + row * stride + width * 3])
        for row in range(height)
    )


async def capture(turn: Turn, before_frame=None) -> Pixels:
    if not turn.consented:
        raise PermissionError("One-frame consent is required")
    turn.check()
    bus = await asyncio.wait_for(MessageBus(negotiate_unix_fd=True).connect(), timeout=2)
    session_path = None
    pending = set()
    responses = {}
    revoked = False

    async def call(path, interface, member, signature="", body=None):
        reply = await asyncio.wait_for(
            bus.call(
                Message(
                    destination=DEST,
                    path=path,
                    interface=interface,
                    member=member,
                    signature=signature,
                    body=body or [],
                )
            ),
            timeout=2,
        )
        if reply.message_type == MessageType.ERROR:
            raise RuntimeError("Desktop portal unavailable. Check the desktop session.")
        return reply

    def handler(msg):
        nonlocal revoked
        if msg.message_type == MessageType.SIGNAL:
            if msg.interface == "org.freedesktop.portal.Request" and msg.member == "Response":
                if msg.path in pending:
                    responses[msg.path] = msg.body
            if msg.path == session_path and msg.member == "Closed":
                revoked = True
                turn.cancelled.set()

    async def request(member, signature, body):
        turn.check()
        token = "saypoint_" + uuid4().hex
        request_path = (
            "/org/freedesktop/portal/desktop/request/"
            + bus.unique_name[1:].replace(".", "_")
            + "/"
            + token
        )
        pending.add(request_path)
        body[-1]["handle_token"] = Variant("s", token)
        reply = await call(PATH, IFACE, member, signature, body)
        if reply.body[0] != request_path:
            raise RuntimeError("Portal returned an unexpected request handle")
        while request_path not in responses:
            turn.check()
            await asyncio.sleep(0.04)
        pending.discard(request_path)
        code, results = responses.pop(request_path)
        if code != 0:
            raise PermissionError("Sharing cancelled or denied. No frame captured.")
        return results

    bus.add_message_handler(handler)
    try:
        # Subscribe before invoking requests, including responses emitted before method return.
        for interface in ("org.freedesktop.portal.Request", "org.freedesktop.portal.Session"):
            await asyncio.wait_for(
                bus.call(
                    Message(
                        destination="org.freedesktop.DBus",
                        path="/org/freedesktop/DBus",
                        interface="org.freedesktop.DBus",
                        member="AddMatch",
                        signature="s",
                        body=[f"type='signal',interface='{interface}'"],
                    )
                ),
                timeout=2,
            )
        props = await call(PATH, "org.freedesktop.DBus.Properties", "GetAll", "s", [IFACE])
        values = props.body[0]
        if values.get("version", Variant("u", 0)).value < 1:
            raise RuntimeError("ScreenCast portal is unsupported")
        if not values.get("AvailableSourceTypes", Variant("u", 0)).value & 1:
            raise RuntimeError("This portal cannot share a monitor")
        result = await request(
            "CreateSession",
            "a{sv}",
            [
                {
                    "session_handle_token": Variant("s", "saypoint_" + uuid4().hex),
                }
            ],
        )
        session_path = result["session_handle"].value
        await request(
            "SelectSources",
            "oa{sv}",
            [
                session_path,
                {
                    "types": Variant("u", 1),
                    "multiple": Variant("b", False),
                    "cursor_mode": Variant("u", 1),
                },
            ],
        )
        result = await request("Start", "osa{sv}", [session_path, "", {}])
        turn.check()
        if before_frame:
            await before_frame()
            turn.check()
        streams = result["streams"].value
        if len(streams) != 1:
            raise RuntimeError("Select exactly one display")
        node_id, _metadata = streams[0]
        reply = await call(PATH, IFACE, "OpenPipeWireRemote", "oa{sv}", [session_path, {}])
        fds = reply.unix_fds
        try:
            fd = fds[reply.body[0]]
            pixels = await asyncio.to_thread(read_frame, fd, node_id, turn)
            turn.check()
            if revoked:
                raise InterruptedError("Screen sharing stopped")
            return pixels
        finally:
            for fd in fds:
                os.close(fd)
    finally:
        for path in pending:
            try:
                await call(path, "org.freedesktop.portal.Request", "Close")
            except Exception:
                pass
        if session_path:
            try:
                await call(session_path, "org.freedesktop.portal.Session", "Close")
            except Exception:
                pass
        bus.remove_message_handler(handler)
        bus.disconnect()


def read_frame(fd: int, node_id: int, turn: Turn) -> Pixels:
    try:
        import gi

        gi.require_version("Gst", "1.0")
        gi.require_version("GstApp", "1.0")
        gi.require_version("GstVideo", "1.0")
        from gi.repository import Gst, GstVideo
    except (ImportError, ValueError) as exc:
        raise RuntimeError("Install the documented system GStreamer dependencies") from exc
    Gst.init(None)
    if not Gst.ElementFactory.find("pipewiresrc"):
        raise RuntimeError("Install gstreamer1.0-pipewire to capture")
    pipeline = Gst.parse_launch(
        f"pipewiresrc fd={fd} path={int(node_id)} do-timestamp=true ! "
        "videoconvert ! video/x-raw,format=RGB ! "
        "appsink name=frame max-buffers=1 drop=true sync=false"
    )
    sink = pipeline.get_by_name("frame")
    try:
        if pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise RuntimeError("Could not start the selected PipeWire stream")
        while True:
            turn.check()
            sample = sink.emit("try-pull-sample", 50 * Gst.MSECOND)
            if sample is None:
                error = pipeline.get_bus().pop_filtered(Gst.MessageType.ERROR)
                if error:
                    raise RuntimeError("Capture failed. Choose the display again.")
                continue
            info = GstVideo.VideoInfo.new_from_caps(sample.get_caps())
            width, height = info.width, info.height
            if width <= 0 or height <= 0 or width * height > 40_000_000:
                raise RuntimeError("Unsupported display dimensions")
            buffer = sample.get_buffer()
            ok, mapping = buffer.map(Gst.MapFlags.READ)
            if not ok:
                raise RuntimeError("Could not read the captured frame")
            try:
                # Respect row stride (RGB widths need not be aligned to four bytes).
                stride, offset = info.stride[0], info.offset[0]
                rgb = packed_rgb(mapping.data, width, height, stride, offset)
            finally:
                buffer.unmap(mapping)
            turn.check()
            return Pixels(width, height, rgb, f"pipewire:{node_id}")
    finally:
        pipeline.set_state(Gst.State.NULL)

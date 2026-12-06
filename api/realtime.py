"""The single-process WebSocket registry and one-use tickets (RT-01–03)."""

import asyncio
import json
import secrets
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field

from fastapi import APIRouter, FastAPI, WebSocket, WebSocketDisconnect

import services
from auth import CurrentUser
from config import settings
from schemas import CamelModel, errors

TICKET_SECONDS = 30
MAX_CONNECTIONS = 5
MAX_MESSAGE_BYTES = 1024

router = APIRouter(tags=["realtime"])


@dataclass(frozen=True)
class Ticket:
    user_id: int
    role: str
    expires_at: float


@dataclass(eq=False)
class Connection:
    socket: WebSocket
    ticket: Ticket
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def send(self, event: dict) -> None:
        async with self.send_lock:
            await asyncio.wait_for(self.socket.send_json(event), timeout=1)


class Hub:
    def __init__(self):
        self.tickets: dict[str, Ticket] = {}
        self.connections: dict[int, set[Connection]] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self.queue: asyncio.Queue[list[dict]] | None = None

    def issue_ticket(self, user_id: int, role: str) -> str:
        now = time.monotonic()
        self.tickets = {key: ticket for key, ticket in self.tickets.items() if ticket.expires_at > now}
        value = secrets.token_urlsafe(32)
        self.tickets[value] = Ticket(user_id, role, now + TICKET_SECONDS)
        return value

    def take_ticket(self, value: str) -> Ticket | None:
        ticket = self.tickets.pop(value, None)
        return ticket if ticket and ticket.expires_at > time.monotonic() else None

    def add(self, connection: Connection) -> bool:
        active = self.connections.setdefault(connection.ticket.user_id, set())
        if len(active) >= MAX_CONNECTIONS:
            return False
        active.add(connection)
        return True

    def remove(self, connection: Connection) -> None:
        user_id = connection.ticket.user_id
        if user_id in self.connections:
            self.connections[user_id].discard(connection)
            if not self.connections[user_id]:
                del self.connections[user_id]

    def publish(self, events: list[dict]) -> None:
        # REST mutations may commit on a FastAPI worker thread.
        loop, queue = self.loop, self.queue
        if loop is not None and queue is not None:
            with suppress(RuntimeError):
                loop.call_soon_threadsafe(queue.put_nowait, events)

    async def dispatch(self, queue: asyncio.Queue[list[dict]]) -> None:
        while True:
            for event in await queue.get():
                admin_only = event["type"] == "lesson.video_status"
                recipients = [
                    connection
                    for active in self.connections.values()
                    for connection in active
                    if not admin_only or connection.ticket.role == "admin"
                ]
                await asyncio.gather(*(self.deliver(connection, event) for connection in recipients))

    async def deliver(self, connection: Connection, event: dict) -> None:
        try:
            await connection.send(event)
        except (OSError, RuntimeError, TimeoutError, WebSocketDisconnect):
            self.remove(connection)
            with suppress(OSError, RuntimeError, TimeoutError, WebSocketDisconnect):
                await asyncio.wait_for(connection.socket.close(code=1011), timeout=1)


hub = Hub()
services.add_event_publisher(hub.publish)


@asynccontextmanager
async def lifespan(_: FastAPI):
    hub.loop = asyncio.get_running_loop()
    queue: asyncio.Queue[list[dict]] = asyncio.Queue()
    hub.queue = queue
    worker = asyncio.create_task(hub.dispatch(queue))
    try:
        yield
    finally:
        hub.loop = None
        hub.queue = None
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker
        hub.tickets.clear()
        hub.connections.clear()


class TicketOut(CamelModel):
    ticket: str
    expires_in: int


@router.post(
    "/ws/ticket",
    response_model=TicketOut,
    summary="Issue a one-use WebSocket ticket that expires after 30 seconds",
    responses=errors(401),
)
async def issue_ticket(user: CurrentUser):
    return TicketOut(ticket=hub.issue_ticket(user.id, user.role), expires_in=TICKET_SECONDS)


def is_ping(message: bytes) -> bool:
    if len(message) > MAX_MESSAGE_BYTES:
        return False
    try:
        return json.loads(message) == {"type": "ping"}
    except (ValueError, RecursionError):
        return False


@router.websocket("/ws")
async def course_events(socket: WebSocket):
    if socket.headers.get("origin") != settings.frontend_origin:
        await socket.close()
        return
    ticket = hub.take_ticket(socket.query_params.get("ticket", ""))
    if ticket is None:
        await socket.close()
        return

    await socket.accept()
    connection = Connection(socket, ticket)
    if not hub.add(connection):
        await socket.close(code=4429)
        return
    try:
        while True:
            message = await socket.receive()
            if message["type"] == "websocket.disconnect":
                return
            text = message.get("text")
            if text is None or len(text) > MAX_MESSAGE_BYTES or not is_ping(text.encode("utf-8")):
                await socket.close(code=1008)
                return
            await connection.send({"type": "pong"})
    except (OSError, RuntimeError, WebSocketDisconnect, TimeoutError):
        return
    finally:
        hub.remove(connection)

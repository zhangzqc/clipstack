"""Cross-device sync engine for ClipStack.

Uses WebSocket relay server and match code pairing to sync
clipboard entries between devices (Linux, macOS, Windows).

Architecture:
    Device A <──WebSocket──> Relay Server <──WebSocket──> Device B
                               │
                          Match Code
                       (shared between paired devices)
"""

import asyncio
import json
import logging
import os
import random
import string
import time
from typing import Dict, List, Optional, Set

try:
    import websockets
    import websockets.server
except ImportError:
    websockets = None  # type: ignore

logger = logging.getLogger("clipstack.sync")

# ─── Match Code Generation ─────────────────────────────────────────

def generate_match_code(length: int = 8, separator: int = 4) -> str:
    """Generate a human-friendly match code like 'AX7K-M2PQ'.

    Args:
        length: Total character count (excluding separators).
        separator: Insert a dash every N characters.

    Returns:
        Uppercase alphanumeric match code string.
    """
    chars = string.ascii_uppercase + string.digits
    # Avoid ambiguous chars: 0/O, 1/I/L
    chars = chars.replace("O", "").replace("0", "").replace("I", "").replace("L", "")
    code = "".join(random.choice(chars) for _ in range(length))
    # Insert separator dashes
    parts = [code[i:i + separator] for i in range(0, length, separator)]
    return "-".join(parts)


# ─── Message Protocol ──────────────────────────────────────────────

class SyncMessage:
    """Structured sync message."""

    PUSH = "push"
    POP = "pop"
    SYNC_FULL = "sync_full"
    PING = "ping"
    PONG = "pong"
    JOIN = "join"
    LEAVE = "leave"
    ERROR = "error"

    @staticmethod
    def encode(msg_type: str, **kwargs) -> str:
        """Encode a sync message to JSON string."""
        payload = {"type": msg_type, "ts": time.time()}
        payload.update(kwargs)
        return json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def decode(raw: str) -> dict:
        """Decode a JSON sync message."""
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"type": "error", "reason": "invalid_json"}


# ─── Relay Server ──────────────────────────────────────────────────

class RelayServer:
    """WebSocket relay server that routes messages by match code rooms.

    The relay does NOT store clipboard data — it only forwards messages
    between devices that share the same match code.
    """

    ROOM_TIMEOUT = 86400  # 24 hours in seconds

    def __init__(self, host: str = "0.0.0.0", port: int = 9876):
        if websockets is None:
            raise ImportError(
                "websockets package required for relay. "
                "Install with: pip install clipstack[sync]"
            )
        self.host = host
        self.port = port
        # room_code -> {"clients": set of ws, "last_activity": float}
        self.rooms: Dict[str, dict] = {}
        self._server = None

    def _cleanup_expired_rooms(self):
        """Remove rooms with no activity for ROOM_TIMEOUT seconds."""
        now = time.time()
        expired = [
            code for code, room in self.rooms.items()
            if not room["clients"] and (now - room["last_activity"]) > self.ROOM_TIMEOUT
        ]
        for code in expired:
            logger.info(f"Room {code} expired, cleaning up")
            del self.rooms[code]

    async def _register(self, ws, room_code: str):
        """Register a websocket client in a room."""
        if room_code not in self.rooms:
            self.rooms[room_code] = {"clients": set(), "last_activity": time.time()}
        self.rooms[room_code]["clients"].add(ws)
        self.rooms[room_code]["last_activity"] = time.time()
        logger.info(f"Client joined room {room_code} ({len(self.rooms[room_code]['clients'])} clients)")

    async def _unregister(self, ws, room_code: str):
        """Remove a websocket client from a room."""
        if room_code in self.rooms:
            self.rooms[room_code]["clients"].discard(ws)
            self.rooms[room_code]["last_activity"] = time.time()
            count = len(self.rooms[room_code]["clients"])
            logger.info(f"Client left room {room_code} ({count} clients remaining)")
            if count == 0:
                # Don't delete immediately — allow reconnects within timeout
                pass

    async def _broadcast(self, ws, room_code: str, message: str):
        """Broadcast a message to all other clients in the same room."""
        if room_code not in self.rooms:
            return
        targets = [c for c in self.rooms[room_code]["clients"] if c != ws]
        if not targets:
            return
        # websockets >= 12.0 uses broadcast on the server
        for target in targets:
            try:
                await target.send(message)
            except Exception:
                logger.warning(f"Failed to send to client in room {room_code}")

    async def _handler(self, ws):
        """Handle a single WebSocket connection."""
        room_code = None
        try:
            async for raw_message in ws:
                msg = SyncMessage.decode(raw_message)
                msg_type = msg.get("type")

                if msg_type == SyncMessage.JOIN:
                    room_code = msg.get("code", "").upper().strip()
                    if not room_code:
                        await ws.send(SyncMessage.encode(
                            SyncMessage.ERROR, reason="missing_code"
                        ))
                        continue
                    await self._register(ws, room_code)
                    await ws.send(SyncMessage.encode("joined", code=room_code))
                    # Notify other clients in the room
                    await self._broadcast(ws, room_code, SyncMessage.encode(
                        SyncMessage.JOIN, device=str(ws.remote_address)
                    ))

                elif msg_type == SyncMessage.PING:
                    await ws.send(SyncMessage.encode(SyncMessage.PONG))

                elif msg_type in (SyncMessage.PUSH, SyncMessage.POP, SyncMessage.SYNC_FULL):
                    if room_code is None:
                        await ws.send(SyncMessage.encode(
                            SyncMessage.ERROR, reason="not_joined"
                        ))
                        continue
                    self._cleanup_expired_rooms()
                    await self._broadcast(ws, room_code, raw_message)

                else:
                    logger.debug(f"Unknown message type: {msg_type}")

        except websockets.exceptions.ConnectionClosed:
            logger.info("Client disconnected")
        finally:
            if room_code:
                await self._unregister(ws, room_code)

    async def start(self):
        """Start the relay server."""
        logger.info(f"📡 Relay server starting on ws://{self.host}:{self.port}")
        async with websockets.server.serve(self._handler, self.host, self.port):
            await asyncio.Future()  # Run forever

    def run(self):
        """Run the relay server (blocking)."""
        asyncio.run(self.start())


# ─── Sync Client ───────────────────────────────────────────────────

class SyncClient:
    """WebSocket client that connects to a relay and syncs clipboard entries.

    Usage:
        client = SyncClient(store, "ws://192.168.1.100:9876", "AX7K-M2PQ")
        asyncio.run(client.connect())
    """

    RECONNECT_DELAY = 3  # seconds
    PING_INTERVAL = 30   # seconds

    def __init__(self, store, server_url: str, match_code: str):
        if websockets is None:
            raise ImportError(
                "websockets package required for sync. "
                "Install with: pip install clipstack[sync]"
            )
        self.store = store
        self.server_url = server_url.rstrip("/")
        self.match_code = match_code.upper().strip()
        self._ws = None
        self._running = False

    async def _on_message(self, msg: dict):
        """Handle an incoming sync message."""
        msg_type = msg.get("type")

        if msg_type == SyncMessage.PUSH:
            content = msg.get("content", "")
            tags = msg.get("tags", [])
            try:
                self.store.push(content, tags=tags)
                logger.info(f"Synced push: {len(content)} chars")
            except Exception as e:
                logger.error(f"Failed to sync push: {e}")

        elif msg_type == SyncMessage.POP:
            # Remote pop — we just log it, don't pop locally
            logger.info("Remote device popped an entry")

        elif msg_type == SyncMessage.SYNC_FULL:
            # Full sync — merge entries from remote
            entries = msg.get("entries", [])
            for entry in entries:
                try:
                    self.store.push(
                        entry.get("content", ""),
                        tags=entry.get("tags", []),
                    )
                except Exception:
                    pass
            logger.info(f"Full sync: received {len(entries)} entries")

        elif msg_type == SyncMessage.JOIN:
            # Another device joined — send full sync
            if self._ws and self._ws.open:
                entries = self.store.list_entries(limit=1000)
                payload = SyncMessage.encode(
                    SyncMessage.SYNC_FULL, entries=entries
                )
                await self._ws.send(payload)
                logger.info(f"Sent full sync ({len(entries)} entries) to new device")

    async def _ping_loop(self):
        """Send periodic pings to keep the connection alive."""
        while self._running:
            await asyncio.sleep(self.PING_INTERVAL)
            if self._ws and self._ws.open:
                try:
                    await self._ws.send(SyncMessage.encode(SyncMessage.PING))
                except Exception:
                    break

    async def connect(self):
        """Connect to the relay server and listen for messages."""
        self._running = True
        asyncio.create_task(self._ping_loop())

        while self._running:
            try:
                logger.info(f"Connecting to {self.server_url} with code {self.match_code}")
                async with websockets.connect(self.server_url) as ws:
                    self._ws = ws
                    # Join the room
                    await ws.send(SyncMessage.encode(
                        SyncMessage.JOIN, code=self.match_code
                    ))
                    logger.info("✅ Connected! Listening for sync messages...")
                    # Send full sync to other devices in the room
                    entries = self.store.list_entries(limit=1000)
                    await ws.send(SyncMessage.encode(
                        SyncMessage.SYNC_FULL, entries=entries
                    ))
                    logger.info(f"Sent {len(entries)} local entries to room")

                    async for raw_message in ws:
                        msg = SyncMessage.decode(raw_message)
                        await self._on_message(msg)

            except websockets.exceptions.ConnectionClosed:
                logger.warning("Connection lost, reconnecting...")
            except ConnectionRefusedError:
                logger.error("Connection refused. Is the relay server running?")
            except Exception as e:
                logger.error(f"Sync error: {e}")

            if self._running:
                await asyncio.sleep(self.RECONNECT_DELAY)

    def disconnect(self):
        """Stop the sync client."""
        self._running = False


# ─── CLI Helpers ────────────────────────────────────────────────────

def cmd_sync_serve(args, store):
    """Handle 'cs sync serve' command — start the relay server."""
    host = getattr(args, "host", "0.0.0.0")
    port = getattr(args, "port", 9876)

    # Generate a match code for this session
    code = generate_match_code()

    print(f"📡 Relay server starting on ws://{host}:{port}")
    print(f"🔑 Match code: {code}")
    print(f"")
    print(f"Share this code with the connecting device:")
    print(f"  cs sync connect ws://<this-ip>:{port} --code {code}")
    print(f"")
    print(f"Press Ctrl+C to stop.")
    print(f"")

    # Configure logging
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    # Store the code so both sides can use the same one
    server = RelayServer(host=host, port=port)
    try:
        server.run()
    except KeyboardInterrupt:
        print("\n👋 Relay server stopped.")


def cmd_sync_connect(args, store):
    """Handle 'cs sync connect' command — connect to a relay."""
    server_url = args.url
    match_code = args.code

    if not match_code:
        print("Error: Match code required. Use --code <CODE>", file=__import__("sys").stderr)
        __import__("sys").exit(1)

    print(f"🔗 Connecting to {server_url} with code {match_code}...")

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    client = SyncClient(store, server_url, match_code)
    try:
        asyncio.run(client.connect())
    except KeyboardInterrupt:
        client.disconnect()
        print("\n👋 Sync disconnected.")

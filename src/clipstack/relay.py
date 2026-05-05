"""Standalone WebSocket relay server for ClipStack.

Run directly:
    python -m clipstack.relay
    cs relay

The relay server is a message router — it does NOT store clipboard data.
It simply forwards messages between devices that share the same match code.
"""

import argparse
import logging
import sys

from .sync import RelayServer, generate_match_code

logger = logging.getLogger("clipstack.relay")


def main():
    """Entry point for the standalone relay server."""
    parser = argparse.ArgumentParser(
        prog="clipstack-relay",
        description="📡 ClipStack WebSocket Relay Server",
    )
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=9876, help="Listen port (default: 9876)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    # Configure logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    # Generate match code
    code = generate_match_code()

    print()
    print("╔══════════════════════════════════════════╗")
    print("║    📡 ClipStack Relay Server             ║")
    print("╠══════════════════════════════════════════╣")
    print(f"║  Host:   ws://{args.host}:{args.port:<18}║")
    print(f"║  Code:   {code:<30}║")
    print("╠══════════════════════════════════════════╣")
    print("║  Share this code with connecting device: ║")
    print(f"║  cs sync connect ws://<ip>:{args.port} --code {code.split('-')[0]}... ║")
    print("╚══════════════════════════════════════════╝")
    print()
    print("Press Ctrl+C to stop.")
    print()

    server = RelayServer(host=args.host, port=args.port)
    try:
        server.run()
    except KeyboardInterrupt:
        print("\n👋 Relay server stopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()

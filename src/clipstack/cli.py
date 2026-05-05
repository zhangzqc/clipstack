"""CLI interface for clipstack."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from typing import Optional

from . import __version__
from .store import ClipStore, ClipStackError, EntryNotFoundError

# ---------------------------------------------------------------------------
# Windows ANSI color support
# ---------------------------------------------------------------------------
_IS_WINDOWS = os.name == "nt"
_ANSI_ENABLED = True

if _IS_WINDOWS:
    try:
        os.system("")  # Enable ANSI on Windows 10+
        try:
            import colorama  # noqa: F401
            colorama.just_fix_windows_console()
        except ImportError:
            pass
    except Exception:
        _ANSI_ENABLED = False
else:
    _ANSI_ENABLED = True


# Color codes for terminal output
BOLD = "\033[1m" if _ANSI_ENABLED else ""
DIM = "\033[2m" if _ANSI_ENABLED else ""
RED = "\033[31m" if _ANSI_ENABLED else ""
GREEN = "\033[32m" if _ANSI_ENABLED else ""
YELLOW = "\033[33m" if _ANSI_ENABLED else ""
BLUE = "\033[34m" if _ANSI_ENABLED else ""
CYAN = "\033[36m" if _ANSI_ENABLED else ""
RESET = "\033[0m" if _ANSI_ENABLED else ""


# ---------------------------------------------------------------------------
# Clipboard helpers
# ---------------------------------------------------------------------------

def _copy_to_clipboard(content: str) -> bool:
    """Copy content to the system clipboard.

    Returns True on success, False on failure.
    """
    try:
        if _IS_WINDOWS:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-command", "Set-Clipboard -Value '$input'"],
                input=content,
                text=True,
                capture_output=True,
                timeout=10,
            )
            return proc.returncode == 0
        elif sys.platform == "darwin":
            proc = subprocess.run(
                ["pbcopy"],
                input=content,
                text=True,
                capture_output=True,
                timeout=10,
            )
            return proc.returncode == 0
        else:
            # Linux — try xclip first, then xsel, then wl-copy
            for cmd_name in ["xclip", "xsel", "wl-copy"]:
                if shutil.which(cmd_name):
                    if cmd_name == "xclip":
                        proc = subprocess.run(
                            ["xclip", "-selection", "clipboard"],
                            input=content, text=True,
                            capture_output=True, timeout=10,
                        )
                    elif cmd_name == "xsel":
                        proc = subprocess.run(
                            ["xsel", "--clipboard", "--input"],
                            input=content, text=True,
                            capture_output=True, timeout=10,
                        )
                    else:  # wl-copy
                        proc = subprocess.run(
                            ["wl-copy"],
                            input=content, text=True,
                            capture_output=True, timeout=10,
                        )
                    return proc.returncode == 0
            return False
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return False


def _paste_from_clipboard() -> Optional[str]:
    """Read content from the system clipboard.

    Returns the clipboard text, or None on failure.
    """
    try:
        if _IS_WINDOWS:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-command", "Get-Clipboard"],
                capture_output=True, text=True, timeout=10,
            )
            if proc.returncode == 0:
                return proc.stdout.rstrip("\r\n") or None
            return None
        elif sys.platform == "darwin":
            proc = subprocess.run(
                ["pbpaste"],
                capture_output=True, text=True, timeout=10,
            )
            if proc.returncode == 0:
                return proc.stdout or None
            return None
        else:
            # Linux — try xclip, xsel, wl-paste
            for cmd_name in ["xclip", "xsel", "wl-paste"]:
                if shutil.which(cmd_name):
                    if cmd_name == "xclip":
                        proc = subprocess.run(
                            ["xclip", "-selection", "clipboard", "-o"],
                            capture_output=True, text=True, timeout=10,
                        )
                    elif cmd_name == "xsel":
                        proc = subprocess.run(
                            ["xsel", "--clipboard", "--output"],
                            capture_output=True, text=True, timeout=10,
                        )
                    else:  # wl-paste
                        proc = subprocess.run(
                            ["wl-paste"],
                            capture_output=True, text=True, timeout=10,
                        )
                    if proc.returncode == 0:
                        return proc.stdout or None
            return None
    except (subprocess.SubprocessError, OSError, FileNotFoundError):
        return None


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _fmt_time(timestamp: float) -> str:
    """Format a Unix timestamp to a human-readable relative time."""
    delta = datetime.now().timestamp() - timestamp
    if delta < 60:
        return f"{int(delta)}s ago"
    elif delta < 3600:
        return f"{int(delta / 60)}m ago"
    elif delta < 86400:
        return f"{int(delta / 3600)}h ago"
    elif delta < 604800:
        return f"{int(delta / 86400)}d ago"
    else:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")


def _fmt_content(content: str, max_len: int = 80) -> str:
    """Format content for display, truncating if needed."""
    one_liner = content.replace("\n", "↵").strip()
    if len(one_liner) > max_len:
        return one_liner[: max_len - 3] + "..."
    return one_liner


def _print_entry(entry: dict, index: int = None, verbose: bool = False):
    """Pretty-print a single entry."""
    prefix = f"{BOLD}{BLUE}[{entry['id']}]{RESET}" if index is None else f"{BOLD}{BLUE}[{index}]{RESET}"
    pin_icon = f"{YELLOW}📌{RESET}" if entry.get("pinned") else "  "
    content = entry["content"] if verbose else _fmt_content(entry["content"])
    tags_str = " ".join(f"{CYAN}#{t}{RESET}" for t in entry.get("tags", []))
    time_str = f"{DIM}{_fmt_time(entry['created_at'])}{RESET}"

    print(f"{pin_icon} {prefix} {content}")
    if tags_str:
        print(f"   {tags_str} {time_str}")
    elif not verbose:
        print(f"   {time_str}")


def _print_entry_content_only(entry: dict):
    """Print just the content (for piping/copying)."""
    print(entry["content"], end="")


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def cmd_push(args, store: ClipStore):
    """Push content onto the stack."""
    if args.content:
        content = " ".join(args.content)
    elif not sys.stdin.isatty():
        content = sys.stdin.read().rstrip("\n")
    elif args.clipboard:
        # Explicitly read from system clipboard
        content = _paste_from_clipboard()
        if not content:
            print(f"{RED}Error: System clipboard is empty or unavailable.{RESET}", file=sys.stderr)
            sys.exit(1)
    else:
        print(
            f"{RED}Error: No content provided. Use 'cs push <text>', pipe input, "
            f"or 'cs push --clipboard'.{RESET}",
            file=sys.stderr,
        )
        sys.exit(1)

    tags = args.tag if args.tag else None
    entry = store.push(content, tags=tags)
    print(f"{GREEN}✓ Pushed{RESET} [{entry['id']}] {len(content)} chars", file=sys.stderr)


def cmd_pop(args, store: ClipStore):
    """Pop the top entry."""
    try:
        entry = store.pop()
    except EntryNotFoundError:
        print(f"{RED}Stack is empty{RESET}", file=sys.stderr)
        sys.exit(1)
    _print_entry_content_only(entry)


def cmd_list(args, store: ClipStore):
    """List entries."""
    entries = store.list_entries(
        limit=args.limit,
        tag=args.tag,
        pinned_only=args.pinned,
    )
    if not entries:
        print(f"{DIM}No entries found{RESET}")
        return
    for i, entry in enumerate(entries):
        _print_entry(entry, index=i + 1, verbose=args.verbose)


def cmd_search(args, store: ClipStore):
    """Search entries."""
    entries = store.search(query=" ".join(args.query), limit=args.limit)
    if not entries:
        print(f"{DIM}No matches found{RESET}")
        return
    verbose = getattr(args, "verbose", False)
    for i, entry in enumerate(entries):
        _print_entry(entry, index=i + 1, verbose=verbose)


def cmd_get(args, store: ClipStore):
    """Get a specific entry by ID."""
    try:
        entry = store.get(args.id)
    except EntryNotFoundError:
        print(f"{RED}Entry {args.id} not found{RESET}", file=sys.stderr)
        sys.exit(1)
    if args.copy:
        _print_entry_content_only(entry)
    else:
        _print_entry(entry, verbose=True)


def cmd_yank(args, store: ClipStore):
    """Copy an entry's content to the system clipboard."""
    try:
        entry = store.get(args.id)
    except EntryNotFoundError:
        print(f"{RED}Entry {args.id} not found{RESET}", file=sys.stderr)
        sys.exit(1)

    content = entry["content"]
    if _copy_to_clipboard(content):
        print(f"{GREEN}✓ Yanked{RESET} [{args.id}] to clipboard ({len(content)} chars)", file=sys.stderr)
    else:
        # Fallback: just print to stdout so user can pipe manually
        print(f"{YELLOW}⚠ Could not copy to clipboard; falling back to stdout.{RESET}", file=sys.stderr)
        print(content, end="")


def cmd_paste(args, store: ClipStore):
    """Push current system clipboard content onto the stack."""
    content = _paste_from_clipboard()
    if not content:
        print(f"{RED}Error: System clipboard is empty or unavailable.{RESET}", file=sys.stderr)
        sys.exit(1)
    tags = args.tag if args.tag else None
    entry = store.push(content, tags=tags)
    print(f"{GREEN}✓ Pasted{RESET} [{entry['id']}] from clipboard ({len(content)} chars)", file=sys.stderr)


def cmd_delete(args, store: ClipStore):
    """Delete an entry."""
    try:
        store.delete(args.id)
        print(f"{GREEN}✓ Deleted{RESET} entry {args.id}", file=sys.stderr)
    except EntryNotFoundError:
        print(f"{RED}Entry {args.id} not found{RESET}", file=sys.stderr)
        sys.exit(1)


def cmd_pin(args, store: ClipStore):
    """Pin/unpin an entry."""
    try:
        if args.unpin:
            entry = store.unpin(args.id)
            print(f"{GREEN}✓ Unpinned{RESET} entry {args.id}", file=sys.stderr)
        else:
            entry = store.pin(args.id)
            print(f"{YELLOW}📌 Pinned{RESET} entry {args.id}", file=sys.stderr)
    except EntryNotFoundError:
        print(f"{RED}Entry {args.id} not found{RESET}", file=sys.stderr)
        sys.exit(1)


def cmd_tag(args, store: ClipStore):
    """Tag an entry."""
    try:
        entry = store.tag(args.id, args.tags)
        tag_str = " ".join(f"#{t}" for t in args.tags)
        print(f"{GREEN}✓ Tagged{RESET} [{args.id}] {CYAN}{tag_str}{RESET}", file=sys.stderr)
    except EntryNotFoundError:
        print(f"{RED}Entry {args.id} not found{RESET}", file=sys.stderr)
        sys.exit(1)


def cmd_clear(args, store: ClipStore):
    """Clear entries."""
    count = store.clear(include_pinned=args.all)
    print(f"{GREEN}✓ Cleared{RESET} {count} entries", file=sys.stderr)


def cmd_stats(args, store: ClipStore):
    """Show statistics."""
    stats = store.stats()
    print(f"{BOLD}📊 ClipStack Stats{RESET}")
    print(f"  Total entries:  {stats['total_entries']}")
    print(f"  Pinned entries: {stats['pinned_entries']}")
    size_kb = stats["db_size_bytes"] / 1024
    print(f"  DB size:        {size_kb:.1f} KB")
    print(f"  DB path:        {stats['db_path']}")


def cmd_sync(args, store: ClipStore):
    """Handle sync subcommands (serve / connect)."""
    try:
        from .sync import RelayServer, SyncClient, generate_match_code
    except ImportError:
        print(f"{RED}Error: sync module not available. Install with: pip install clipstack[sync]{RESET}", file=sys.stderr)
        sys.exit(1)

    subcmd = args.sync_action

    if subcmd == "serve":
        host = getattr(args, "host", "0.0.0.0")
        port = getattr(args, "port", 9876)
        code = generate_match_code()
        print(f"📡 Relay server starting on ws://{host}:{port}")
        print(f"🔑 Match code: {code}")
        print()
        print(f"Share this code with the connecting device:")
        print(f"  cs sync connect ws://<this-ip>:{port} --code {code}")
        print()
        print("Press Ctrl+C to stop.")
        print()
        import logging
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        server = RelayServer(host=host, port=port)
        try:
            server.run()
        except KeyboardInterrupt:
            print("\n👋 Relay server stopped.")

    elif subcmd == "connect":
        server_url = args.url
        match_code = args.code
        if not match_code:
            print(f"{RED}Error: Match code required. Use --code <CODE>{RESET}", file=sys.stderr)
            sys.exit(1)
        print(f"🔗 Connecting to {server_url} with code {match_code}...")
        import logging
        logging.basicConfig(level=logging.INFO, format="%(message)s")
        client = SyncClient(store, server_url, match_code)
        try:
            import asyncio
            asyncio.run(client.connect())
        except KeyboardInterrupt:
            client.disconnect()
            print("\n👋 Sync disconnected.")
    else:
        print(f"{RED}Unknown sync action: {subcmd}{RESET}", file=sys.stderr)
        print("Use 'cs sync serve' or 'cs sync connect'", file=sys.stderr)
        sys.exit(1)


def cmd_relay(args, store: ClipStore):
    """Quick-start a relay server (alias for sync serve)."""
    try:
        from .sync import RelayServer, generate_match_code
    except ImportError:
        print(f"{RED}Error: sync module not available. Install with: pip install clipstack[sync]{RESET}", file=sys.stderr)
        sys.exit(1)

    host = getattr(args, "host", "0.0.0.0")
    port = getattr(args, "port", 9876)
    code = generate_match_code()

    print()
    print("╔══════════════════════════════════════════╗")
    print("║    📡 ClipStack Relay Server             ║")
    print("╠══════════════════════════════════════════╣")
    print(f"║  Host:   ws://{host}:{port:<18}║")
    print(f"║  Code:   {code:<30}║")
    print("╠══════════════════════════════════════════╣")
    print("║  Share this code with connecting device: ║")
    print(f"║  cs sync connect ws://<ip>:{port}         ║")
    print(f"║           --code {code:<23}║")
    print("╚══════════════════════════════════════════╝")
    print()
    print("Press Ctrl+C to stop.")
    print()

    import logging
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    server = RelayServer(host=host, port=port)
    try:
        server.run()
    except KeyboardInterrupt:
        print("\n👋 Relay server stopped.")


def cmd_match(args, store: ClipStore):
    """Generate a match code for clipboard sync pairing."""
    try:
        from .sync import generate_match_code
    except ImportError:
        print(f"{RED}Error: sync module not available. Install with: pip install clipstack[sync]{RESET}", file=sys.stderr)
        sys.exit(1)

    code = generate_match_code()
    print(f"{GREEN}🔑 Match code:{RESET} {code}")
    print(f"Use this code to pair devices with 'cs sync connect'")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="cs",
        description="📋 ClipStack — CLI clipboard stack manager",
        epilog="Examples:\n"
        "  cs push \"hello world\"     Push text\n"
        "  echo \"data\" | cs push     Pipe input\n"
        "  cs push --clipboard       Push from system clipboard\n"
        "  cs pop                    Pop top entry\n"
        "  cs list                   List recent entries\n"
        "  cs search \"api key\"       Search entries\n"
        "  cs yank 5                 Copy entry #5 to clipboard\n"
        "  cs paste                  Push system clipboard content\n"
        "  cs tag 3 nginx docker     Tag entry #3\n"
        "  cs pin 5                  Pin entry #5\n"
        "  cs relay                  Start sync relay server\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--db", help="Custom database path", default=None)

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # push
    p_push = subparsers.add_parser("push", help="Push content onto the stack")
    p_push.add_argument("content", nargs="*", help="Content text (or pipe stdin)")
    p_push.add_argument("-t", "--tag", action="append", help="Add tag (repeatable)")
    p_push.add_argument("-b", "--clipboard", action="store_true", help="Push from system clipboard")

    # pop
    subparsers.add_parser("pop", help="Pop the top entry")

    # list
    p_list = subparsers.add_parser("list", aliases=["ls"], help="List entries")
    p_list.add_argument("-n", "--limit", type=int, default=20, help="Max entries (default: 20)")
    p_list.add_argument("-t", "--tag", help="Filter by tag")
    p_list.add_argument("-p", "--pinned", action="store_true", help="Only pinned entries")
    p_list.add_argument("-v", "--verbose", action="store_true", help="Show full content")

    # search
    p_search = subparsers.add_parser("search", help="Search entries (FTS5)")
    p_search.add_argument("query", nargs="+", help="Search terms")
    p_search.add_argument("-n", "--limit", type=int, default=20, help="Max results")
    p_search.add_argument("-v", "--verbose", action="store_true", help="Show full content")

    # get
    p_get = subparsers.add_parser("get", help="Get entry by ID")
    p_get.add_argument("id", type=int, help="Entry ID")
    p_get.add_argument("-c", "--copy", action="store_true", help="Output content only (for piping)")

    # yank
    p_yank = subparsers.add_parser("yank", help="Copy entry content to system clipboard")
    p_yank.add_argument("id", type=int, help="Entry ID")

    # paste
    p_paste = subparsers.add_parser("paste", help="Push system clipboard content")
    p_paste.add_argument("-t", "--tag", action="append", help="Add tag (repeatable)")

    # delete
    p_delete = subparsers.add_parser("delete", aliases=["rm", "del"], help="Delete an entry")
    p_delete.add_argument("id", type=int, help="Entry ID")

    # pin
    p_pin = subparsers.add_parser("pin", help="Pin/unpin an entry")
    p_pin.add_argument("id", type=int, help="Entry ID")
    p_pin.add_argument("--unpin", action="store_true", help="Unpin instead")

    # tag
    p_tag = subparsers.add_parser("tag", help="Set tags for an entry")
    p_tag.add_argument("id", type=int, help="Entry ID")
    p_tag.add_argument("tags", nargs="+", help="Tag names")

    # clear
    p_clear = subparsers.add_parser("clear", help="Clear entries")
    p_clear.add_argument("--all", action="store_true", help="Include pinned entries")

    # stats
    subparsers.add_parser("stats", help="Show storage statistics")

    # sync (with sub-actions)
    p_sync = subparsers.add_parser("sync", help="Cross-device sync commands")
    sync_sub = p_sync.add_subparsers(dest="sync_action", help="Sync actions")

    p_serve = sync_sub.add_parser("serve", help="Start WebSocket relay server")
    p_serve.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0)")
    p_serve.add_argument("--port", type=int, default=9876, help="Port (default: 9876)")

    p_conn = sync_sub.add_parser("connect", help="Connect to a relay server")
    p_conn.add_argument("url", help="Relay server WebSocket URL (e.g. ws://192.168.1.100:9876)")
    p_conn.add_argument("-c", "--code", required=True, help="Match code for pairing")

    # relay (quick-start alias)
    p_relay = subparsers.add_parser("relay", help="Quick-start relay server")
    p_relay.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0)")
    p_relay.add_argument("--port", type=int, default=9876, help="Port (default: 9876)")

    # match
    subparsers.add_parser("match", help="Generate a match code for pairing")

    return parser


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main():
    """Main entry point."""
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    store = ClipStore(db_path=args.db) if args.db else ClipStore()

    commands = {
        "push": cmd_push,
        "pop": cmd_pop,
        "list": cmd_list,
        "ls": cmd_list,
        "search": cmd_search,
        "get": cmd_get,
        "yank": cmd_yank,
        "paste": cmd_paste,
        "delete": cmd_delete,
        "rm": cmd_delete,
        "del": cmd_delete,
        "pin": cmd_pin,
        "tag": cmd_tag,
        "clear": cmd_clear,
        "stats": cmd_stats,
        "sync": cmd_sync,
        "relay": cmd_relay,
        "match": cmd_match,
    }

    handler = commands.get(args.command)
    if handler is None:
        parser.print_help()
        sys.exit(1)

    try:
        handler(args, store)
    except ClipStackError as e:
        print(f"{RED}Error: {e}{RESET}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

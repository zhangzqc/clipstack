"""CLI interface for clipstack."""

import argparse
import json
import sys
from datetime import datetime

from . import __version__
from .store import ClipStore, ClipStackError, EntryNotFoundError

# Color codes for terminal output
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
CYAN = "\033[36m"
RESET = "\033[0m"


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
        print(f"     {tags_str} {time_str}")
    elif not verbose:
        print(f"     {time_str}")


def _print_entry_content_only(entry: dict):
    """Print just the content (for piping/copying)."""
    print(entry["content"], end="")


def cmd_push(args, store: ClipStore):
    """Push content onto the stack."""
    if args.content:
        content = " ".join(args.content)
    elif not sys.stdin.isatty():
        content = sys.stdin.read().rstrip("\n")
    else:
        print(f"{RED}Error: No content provided. Use 'cs push <text>' or pipe input.{RESET}", file=sys.stderr)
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
    for i, entry in enumerate(entries):
        _print_entry(entry, index=i + 1, verbose=args.verbose)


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


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="cs",
        description="📋 ClipStack — CLI clipboard stack manager",
        epilog="Examples:\n"
               "  cs push \"hello world\"          Push text\n"
               "  echo \"data\" | cs push          Pipe input\n"
               "  cs pop                         Pop top entry\n"
               "  cs list                        List recent entries\n"
               "  cs search \"api key\"            Search entries\n"
               "  cs tag 3 nginx docker          Tag entry #3\n"
               "  cs pin 5                       Pin entry #5\n"
               "  cs get 5 -c                    Get entry content only\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--db", help="Custom database path", default=None)

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # push
    p_push = subparsers.add_parser("push", help="Push content onto the stack")
    p_push.add_argument("content", nargs="*", help="Content text (or pipe stdin)")
    p_push.add_argument("-t", "--tag", action="append", help="Add tag (repeatable)")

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

    # get
    p_get = subparsers.add_parser("get", help="Get entry by ID")
    p_get.add_argument("id", type=int, help="Entry ID")
    p_get.add_argument("-c", "--copy", action="store_true", help="Output content only (for piping)")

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

    return parser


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
        "delete": cmd_delete,
        "rm": cmd_delete,
        "del": cmd_delete,
        "pin": cmd_pin,
        "tag": cmd_tag,
        "clear": cmd_clear,
        "stats": cmd_stats,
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

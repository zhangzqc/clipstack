# 📋 ClipStack

> A powerful CLI clipboard stack manager for developers

[![PyPI](https://img.shields.io/pypi/v/clipstack)](https://pypi.org/project/clipstack/)
[![Python](https://img.shields.io/pypi/pyversions/clipstack)](https://pypi.org/project/clipstack/)
[![Tests](https://img.shields.io/badge/tests-47%20passed-green)](https://github.com/zhangzqc/clipstack)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**ClipStack** is a terminal-first clipboard manager that treats your clipboard like a stack. Push, pop, search, tag, and pin — all from the command line. Perfect for developers who juggle IP addresses, API keys, SQL queries, config snippets, and command fragments daily.

## ✨ Features

- 🚀 **Stack-based** — Push/pop with LIFO semantics (like a real clipboard)
- 🔍 **Full-text search** — FTS5-powered instant search across all entries
- 🏷️ **Tagging** — Organize entries with multiple tags
- 📌 **Pin** — Pin important entries so they stay around
- 🔗 **Pipe-friendly** — Accept stdin, output content-only for piping
- 💾 **SQLite storage** — Fast, reliable, concurrent-safe
- 🎨 **Color output** — Beautiful terminal display with relative timestamps
- 🌍 **Unicode support** — Works with Chinese, emoji, and any text

## 📦 Installation

```bash
pip install clipstack
```

Or from source:

```bash
git clone https://github.com/zhangzqc/clipstack.git
cd clipstack
pip install -e .
```

## 🚀 Quick Start

```bash
# Push content
cs push "192.168.1.100"
cs push "SELECT * FROM users WHERE active = 1"

# Push with tags
cs push "api_key_abc123" -t api -t production

# Pipe from commands
echo "debug output" | cs push
cat ~/.ssh/id_rsa.pub | cs push -t ssh

# Pop the top entry (outputs content only)
cs pop

# List recent entries
cs list
cs list -n 50          # Show 50 entries
cs list -t nginx       # Filter by tag
cs list -p             # Only pinned entries
cs list -v             # Verbose (full content)

# Search
cs search "api key"
cs search "nginx OR docker"

# Get a specific entry
cs get 5               # Show entry #5 with details
cs get 5 -c            # Output content only (for piping)

# Tag entries
cs tag 3 nginx docker proxy

# Pin/unpin entries
cs pin 5               # Pin entry #5 (won't be popped)
cs pin 5 --unpin       # Unpin it

# Delete
cs rm 7                # Delete entry #7

# Stats
cs stats               # Show storage stats

# Clear
cs clear               # Clear all non-pinned entries
cs clear --all         # Clear everything including pinned
```

## 📖 Command Reference

| Command | Alias | Description |
|---------|-------|-------------|
| `cs push [text]` | — | Push content (args or stdin) |
| `cs pop` | — | Pop top entry (content to stdout) |
| `cs list` | `cs ls` | List entries |
| `cs search <query>` | — | Full-text search |
| `cs get <id>` | — | Get entry by ID |
| `cs delete <id>` | `rm`, `del` | Delete entry |
| `cs pin <id>` | — | Pin/unpin entry |
| `cs tag <id> <tags...>` | — | Set tags for entry |
| `cs clear` | — | Clear entries |
| `cs stats` | — | Show statistics |

### Flags

| Flag | Description |
|------|-------------|
| `-t, --tag` | Add/filter by tag |
| `-n, --limit` | Max entries to show (default: 20) |
| `-p, --pinned` | Only pinned entries |
| `-v, --verbose` | Show full content |
| `-c, --copy` | Content-only output (for piping) |
| `--all` | Include pinned when clearing |
| `--db PATH` | Custom database path |
| `--version` | Show version |

## 🎯 Use Cases

### DevOps / SRE
```bash
# Save server IPs while troubleshooting
cs push "10.0.1.5" -t prod -t web
cs push "10.0.1.6" -t prod -t db

# Keep important commands pinned
cs push "kubectl rollout restart deployment/api" -t k8s
cs pin 1

# Quick retrieval
cs search "prod web"
```

### Development
```bash
# Save code snippets
cs push "console.log(JSON.stringify(obj, null, 2))" -t debug -t js

# Save API endpoints
cs push "https://api.example.com/v2/users" -t api -t v2

# Pipe git output
git log --oneline -5 | cs push -t gitlog
```

### Data Work
```bash
# Save SQL queries
cs push "SELECT u.name, COUNT(o.id) FROM users u JOIN orders o ON u.id = o.user_id GROUP BY u.name" -t sql -t analytics

# Pop into a file
cs pop > query.sql
```

## 🏗️ Architecture

```
clipstack/
├── src/clipstack/
│   ├── __init__.py      # Package info
│   ├── store.py         # SQLite storage engine
│   └── cli.py           # CLI interface
├── tests/
│   ├── test_store.py    # Store unit tests
│   └── test_cli.py      # CLI integration tests
├── pyproject.toml       # Build config
└── README.md
```

- **Storage**: SQLite with WAL mode for concurrent safety
- **Search**: FTS5 full-text search with automatic index sync
- **CLI**: argparse with subcommands, color output
- **Data location**: `~/.local/share/clipstack/clipstack.db`

## 🧪 Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=clipstack --cov-report=term-missing
```

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch (`git checkout -b feat/amazing-feature`)
3. Commit your changes (`git commit -m 'feat: add amazing feature'`)
4. Push to the branch (`git push origin feat/amazing-feature`)
5. Open a Pull Request

---

Made with ❤️ by [zhangzqc](https://github.com/zhangzqc)

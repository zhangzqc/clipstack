# 📋 ClipStack

> A lightweight CLI clipboard stack manager — push, pop, search, tag, and sync your clipboard across devices.
> 轻量级命令行剪贴板栈管理器 — 推入、弹出、搜索、标签，跨设备同步你的剪贴板。

[![Version](https://img.shields.io/badge/version-0.2.0-blue.svg)](https://github.com/zhangzqc/clipstack)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.8%2B-yellow.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey.svg)](https://github.com/zhangzqc/clipstack)

---

## ✨ Features / 特性

| English | 中文 |
|---|---|
| 🔖 **Stack-based clipboard** — Push/pop with LIFO semantics | 🔖 **栈式剪贴板** — 后进先出的推入/弹出机制 |
| 🔍 **Full-text search** — FTS5-powered instant search | 🔍 **全文搜索** — 基于 FTS5 的即时搜索 |
| 🏷️ **Tagging & pinning** — Organize and pin important entries | 🏷️ **标签与置顶** — 分类管理并置顶重要条目 |
| 📊 **Pipe-friendly** — Seamless stdin/stdout integration | 📊 **管道友好** — 无缝对接标准输入/输出 |
| 🗄️ **SQLite storage** — Zero-config, portable database | 🗄️ **SQLite 存储** — 零配置、可移植的数据库 |
| 🌐 **Cross-device sync** 🆕 — WebSocket relay, match code pairing | 🌐 **跨设备同步** 🆕 — WebSocket 中继，配对码连接 |
| 🪟 **Windows support** 🆕 — System clipboard integration | 🪟 **Windows 支持** 🆕 — 系统剪贴板集成 |
| 📦 **.exe packaging** 🆕 — PyInstaller + NSIS installer | 📦 **.exe 打包** 🆕 — PyInstaller + NSIS 安装程序 |

---

## 📦 Installation / 安装

### pip (Linux / macOS / Windows)

```bash
# Install from PyPI / 从 PyPI 安装
pip install clipstack

# Verify installation / 验证安装
cs --version
```

### Windows .exe Installer / Windows .exe 安装程序

> No Python required — just download and run. / 无需 Python — 下载即用。

1. Go to [Releases](https://github.com/zhangzqc/clipstack/releases) page / 前往 [发布页](https://github.com/zhangzqc/clipstack/releases)
2. Download `ClipStack-Setup-0.2.0.exe` / 下载 `ClipStack-Setup-0.2.0.exe`
3. Run the installer, follow the wizard / 运行安装程序，按向导操作
4. Open a new terminal and use `cs` / 打开新终端即可使用 `cs`

### From Source / 从源码安装

```bash
# Clone the repo / 克隆仓库
git clone https://github.com/zhangzqc/clipstack.git
cd clipstack

# Install in editable mode / 以可编辑模式安装
pip install -e .

# Or build the exe yourself / 或自行构建 exe
pip install pyinstaller
pyinstaller scripts/build.spec
```

---

## 🚀 Quick Start / 快速开始

```bash
# Push text onto the stack / 将文本推入栈
cs push "Hello, ClipStack!"                     # 💬 Save a string / 保存字符串
echo "from pipe" | cs push                      # 📊 Pipe from stdin / 从管道读取

# List entries / 列出条目
cs list                                         # 📋 Show recent entries / 显示最近条目
cs list --tag important                         # 🏷️ Filter by tag / 按标签筛选

# Pop the last entry / 弹出最后一条
cs pop                                          # 🔝 LIFO pop and print / 后进先出弹出并打印

# Search / 搜索
cs search "clipboard"                           # 🔍 Full-text search / 全文搜索

# Tag and pin / 标签与置顶
cs tag 3 urgent                                 # 🏷️ Add tag "urgent" to entry #3 / 给第3条添加标签
cs pin 3                                        # 📌 Pin entry #3 / 置顶第3条

# Yank to system clipboard / 复制到系统剪贴板
cs yank 3                                       # 📋 Copy entry #3 to system clipboard / 将第3条复制到系统剪贴板

# Paste from system clipboard / 从系统剪贴板粘贴
cs paste                                        # 📥 Push current system clipboard content / 将系统剪贴板内容推入栈
```

---

## 🌐 Cross-Device Sync / 跨设备同步

ClipStack uses a **WebSocket relay** architecture with **match code pairing** to securely sync clipboard entries between devices on different platforms (Linux, macOS, Windows).

ClipStack 使用 **WebSocket 中继**架构和**配对码**机制，在不同平台（Linux、macOS、Windows）的设备间安全同步剪贴板条目。

### How It Works / 工作原理

```
┌──────────┐     WebSocket      ┌──────────┐     WebSocket      ┌──────────┐
│  Device A ├──────────────────►│  Relay   ├──────────────────►│  Device B │
│ (Linux)   │◄──────────────────┤  Server  │◄──────────────────┤ (Windows) │
└──────────┘                    └──────────┘                    └──────────┘
                         ▲
                         │  Match Code
                         │  (配对码)
                         └── Shared between devices / 设备间共享
```

1. **Relay server** acts as a message broker — it does NOT store your data. / **中继服务器**仅转发消息，不存储数据。
2. **Match code** ensures only paired devices can exchange entries. / **配对码**确保仅配对设备可交换条目。
3. All entries are **end-to-end paired** — the relay only sees encrypted payloads. / 所有条目通过配对码配对——中继仅看到加密载荷。

### Start a Relay Server / 启动中继服务器

```bash
# Start relay on default port 9876 / 在默认端口 9876 启动中继
cs relay
# ✅ Relay server running on ws://0.0.0.0:9876

# Or specify a custom port / 或指定自定义端口
cs sync serve --port 8080
# ✅ Relay server running on ws://0.0.0.0:8080
```

> 💡 **Tip / 提示**: The relay server prints a **match code** on startup. Share this code with the connecting device. / 启动时会打印**配对码**，将其分享给需要连接的设备。

### Connect Devices / 连接设备

**Step-by-step example / 分步示例：**

```bash
# ━━━ On Device A (Linux) — Start the relay / 在设备A（Linux）上启动中继 ━━━
cs relay
# 📡 Relay server started on ws://192.168.1.100:9876
# 🔑 Match code: AX7K-M2PQ

# ━━━ On Device B (Windows) — Connect to the relay / 在设备B（Windows）上连接中继 ━━━
cs sync connect ws://192.168.1.100:9876 --code AX7K-M2PQ
# ✅ Connected! Devices paired. / 已连接！设备已配对。

# ━━━ Now push on either device, pop on the other / 任一设备推入，另一设备弹出 ━━━
# On Device A / 在设备A上:
cs push "Deploy config for production"

# On Device B / 在设备B上:
cs list                                         # 📋 See the synced entry / 看到同步的条目
cs yank 1                                       # 📋 Yank it to Windows clipboard / 复制到 Windows 剪贴板
```

**Sync behavior / 同步行为：**

| Action / 操作 | Sync Result / 同步结果 |
|---|---|
| `cs push` on any device | Entry propagated to all paired devices / 条目传播到所有配对设备 |
| `cs pop` on one device | Removed locally only; other devices retain copy / 仅本地删除，其他设备保留副本 |
| `cs yank` | Local action — copies to system clipboard of current device / 本地操作——复制到当前设备的系统剪贴板 |

---

## 📖 Command Reference / 命令参考

| Command / 命令 | Description / 描述 |
|---|---|
| `cs push [text]` | Push text onto the stack (or read from stdin) / 将文本推入栈（或从标准输入读取） |
| `cs pop` | Pop the last entry and print to stdout / 弹出最后一条并输出到标准输出 |
| `cs list [--tag T] [--all]` | List entries; filter by tag or show all / 列出条目；按标签筛选或显示全部 |
| `cs search <query>` | Full-text search across all entries / 全文搜索所有条目 |
| `cs show <id>` | Show full content of an entry / 显示条目完整内容 |
| `cs tag <id> <tag>` | Add a tag to an entry / 给条目添加标签 |
| `cs untag <id> <tag>` | Remove a tag from an entry / 移除条目的标签 |
| `cs tags` | List all tags / 列出所有标签 |
| `cs pin <id>` | Pin an entry (won't be popped) / 置顶条目（不会被弹出） |
| `cs unpin <id>` | Unpin an entry / 取消置顶 |
| `cs delete <id>` | Delete an entry / 删除条目 |
| `cs clear` | Clear all unpinned entries / 清除所有未置顶条目 |
| `cs yank <id>` | 🆕 Copy entry content to system clipboard / 将条目内容复制到系统剪贴板 |
| `cs paste` | 🆕 Push current system clipboard content / 将当前系统剪贴板内容推入栈 |
| `cs sync serve [--port 9876]` | 🆕 Start WebSocket relay server / 启动 WebSocket 中继服务器 |
| `cs sync connect <url> --code <code>` | 🆕 Connect to relay with match code / 用配对码连接到中继 |
| `cs relay` | 🆕 Quick-start relay server (alias for sync serve) / 快速启动中继服务器（sync serve 的别名） |
| `cs --version` | Show version / 显示版本 |
| `cs --help` | Show help / 显示帮助 |

---

## 🎯 Use Cases / 使用场景

### DevOps

```bash
# Save SSH configs, API keys, deploy commands / 保存 SSH 配置、API 密钥、部署命令
cs push "kubectl rollout status deployment/api"
cs push "$(cat ~/.ssh/id_rsa.pub)" | cs tag 1 ssh-key

# Yank credentials to clipboard on demand / 按需将凭据复制到剪贴板
cs yank 1
```

### Development / 开发

```bash
# Stack debug snippets, SQL queries, error messages / 堆叠调试片段、SQL 查询、错误信息
echo "SELECT * FROM users WHERE active=1" | cs push
cs tag 2 sql

# Search for that query later / 稍后搜索那条查询
cs search "users active"
```

### Data Work / 数据处理

```bash
# Pipe CSV headers, JSON snippets, transformation results / 管道传输 CSV 头、JSON 片段、转换结果
head -1 data.csv | cs push
jq '.results[0]' response.json | cs push

# Pop into downstream tools / 弹出到下游工具
cs pop | awk -F',' '{print $3}'
```

### Cross-Device Workflow 🆕 / 跨设备工作流 🆕

```bash
# Scenario: Copy a config from your Linux workstation to your Windows laptop
# 场景：将配置从 Linux 工作站复制到 Windows 笔记本

# ━━━ Linux workstation / Linux 工作站 ━━━
cs relay                                        # Start relay / 启动中继
# 🔑 Match code: BX4N-P8ZR

# ━━━ Windows laptop / Windows 笔记本 ━━━
cs sync connect ws://192.168.1.50:9876 --code BX4N-P8ZR
# ✅ Paired!

# ━━━ Linux — push config / Linux — 推入配置 ━━━
cs push "$(cat nginx.conf)"

# ━━━ Windows — yank to clipboard / Windows — 复制到剪贴板 ━━━
cs yank 1                                       # Now Ctrl+V anywhere! / 现在随处可 Ctrl+V！
```

---

## 🏗️ Architecture / 架构

```
clipstack/
├── __init__.py          # Package init / 包初始化
├── cli.py               # CLI entry point (Click) / 命令行入口（Click）
├── stack.py             # Stack operations (push/pop/list) / 栈操作
├── db.py                # SQLite + FTS5 layer / SQLite + FTS5 数据层
├── tags.py              # Tagging & pinning logic / 标签与置顶逻辑
├── sync.py              # 🆕 Sync client & match code pairing / 同步客户端与配对码
├── relay.py             # 🆕 WebSocket relay server / WebSocket 中继服务器
├── clipboard.py         # 🆕 System clipboard integration / 系统剪贴板集成
├── models.py            # Data models / 数据模型
└── utils.py             # Helpers / 工具函数

scripts/
├── build.spec           # PyInstaller spec / PyInstaller 构建配置
└── installer.nsi        # NSIS installer script / NSIS 安装脚本

tests/
├── test_stack.py
├── test_sync.py         # 🆕 Sync tests / 同步测试
└── test_clipboard.py    # 🆕 Clipboard tests / 剪贴板测试
```

### Data Flow / 数据流

```
stdin ──► push ──► SQLite (FTS5) ──► pop ──► stdout
  │                     │
  │                  search │
  │                     │
  │                  tag/pin│
  │                     │
  └── paste ◄── system clipboard ◄── yank
                          ▲
                          │ sync
                          ▼
                    WebSocket Relay ◄──► Remote Device
```

---

## 🪟 Windows Support / Windows 支持

ClipStack v0.2.0 brings first-class Windows support! / ClipStack v0.2.0 带来了一流的 Windows 支持！

### System Clipboard Integration / 系统剪贴板集成

```bash
# Push current Windows clipboard content / 将当前 Windows 剪贴板内容推入栈
cs paste

# Copy entry #5 to Windows clipboard (Ctrl+V anywhere) / 将第5条复制到 Windows 剪贴板（随处 Ctrl+V）
cs yank 5
```

Under the hood, ClipStack uses `pyperclip` for cross-platform clipboard access. On Windows, it falls back to `ctypes` for zero-dependency operation.

底层使用 `pyperclip` 实现跨平台剪贴板访问。在 Windows 上，回退到 `ctypes` 实现零依赖操作。

### .exe Packaging / .exe 打包

| Feature / 特性 | Detail / 详情 |
|---|---|
| **Builder** | PyInstaller (single-file mode) / PyInstaller（单文件模式） |
| **Installer** | NSIS with wizard, PATH setup, uninstaller / NSIS 向导、PATH 配置、卸载程序 |
| **Size** | ~8 MB standalone executable / 约 8 MB 独立可执行文件 |
| **Dependencies** | None — bundled Python runtime / 无——内嵌 Python 运行时 |

```powershell
# Build the .exe yourself / 自行构建 .exe
pip install pyinstaller
pyinstaller scripts/build.spec

# Build the installer / 构建安装程序
makensis scripts/installer.nsi
```

---

## 🧪 Development / 开发

```bash
# Clone and set up / 克隆并配置
git clone https://github.com/zhangzqc/clipstack.git
cd clipstack
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

# Install dev dependencies / 安装开发依赖
pip install -e ".[dev]"

# Run tests / 运行测试
pytest

# Run with coverage / 带覆盖率运行
pytest --cov=clipstack

# Lint / 代码检查
ruff check clipstack/
```

---

## 📜 License / 许可证

MIT License © [zhangzqc](https://github.com/zhangzqc)

本项目基于 MIT 许可证发布，© [zhangzqc](https://github.com/zhangzqc)

See [LICENSE](https://github.com/zhangzqc/clipstack/blob/main/LICENSE) for details. / 详见 [LICENSE](https://github.com/zhangzqc/clipstack/blob/main/LICENSE)。

---

## 🤝 Contributing / 贡献

Contributions are welcome! / 欢迎贡献！

1. **Fork** the repository / **复刻**仓库
2. Create a feature branch: `git checkout -b feature/my-feature` / 创建功能分支：`git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m 'Add my feature'` / 提交更改：`git commit -m 'Add my feature'`
4. Push to the branch: `git push origin feature/my-feature` / 推送分支：`git push origin feature/my-feature`
5. Open a **Pull Request** / 提交 **Pull Request**

Please ensure all tests pass before submitting. / 提交前请确保所有测试通过。

---

<p align="center">
  Made with ❤️ by <a href="https://github.com/zhangzqc">zhangzqc</a>
</p>

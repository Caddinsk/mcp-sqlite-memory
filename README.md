<p align="center">
  <img src="assets/banner.svg" width="100%" alt="mcp-sqlite-memory Banner" />
</p>

<p align="center">
  <img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Caddinsk/mcp-sqlite-memory/ci.yml?style=for-the-badge&label=Python%20CI&labelColor=0D0D12" />
  <img alt="MCP" src="https://img.shields.io/badge/Protocol-MCP%20stdio-00D4FF?style=for-the-badge&labelColor=0D0D12" />
  <img alt="Zero pip" src="https://img.shields.io/badge/pip%20installs-0-2DD4BF?style=for-the-badge&labelColor=0D0D12" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-FFFFFF?style=for-the-badge&labelColor=0D0D12" />
</p>

> 🇺🇸 **Zero-dependency Model Context Protocol (MCP) server** giving AI coding agents persistent cross-session memory backed by **SQLite FTS5 (BM25 full-text ranking)** over JSON-RPC 2.0 stdio.  
> 🇧🇷 **Servidor MCP com zero dependências** que dá memória persistente entre sessões para agentes de IA (**Claude Desktop, Cursor, Antigravity, Windsurf, Claude Code**) usando **SQLite FTS5 (BM25)**.

### Architecture

```mermaid
flowchart LR
  Client["MCP Client (Claude / Cursor / Antigravity)"] <-->|JSON-RPC 2.0 stdio| Server["server.py"]
  Server --> Tools["memory_store · memory_search · memory_delete · memory_list_tags"]
  Tools --> DB["SQLite + FTS5 BM25 Index"]
```

### MCP Client Configuration

```json
{
  "mcpServers": {
    "sqlite-memory": {
      "command": "python",
      "args": ["/path/to/mcp-sqlite-memory/server.py", "--db", "~/.mcp-sqlite-memory/memory.db"]
    }
  }
}
```

### Tests
```bash
python -m unittest discover -s tests -v
```

---
MIT License — Copyright (c) 2026 Caddinsk.

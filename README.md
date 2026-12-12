# mcp-sqlite-memory

<p>
  <img alt="MCP" src="https://img.shields.io/badge/MCP-Model%20Context%20Protocol-00D4FF?style=flat-square" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-FFFFFF?style=flat-square&logo=python&logoColor=black" />
  <img alt="SQLite FTS5" src="https://img.shields.io/badge/SQLite-FTS5%20BM25-2DD4BF?style=flat-square" />
  <img alt="Zero Dependencies" src="https://img.shields.io/badge/pip%20installs-0-0D0D12?style=flat-square" />
</p>

> 🇺🇸 **Zero-dependency Model Context Protocol (MCP) server** giving AI coding agents persistent cross-session memory backed by **SQLite FTS5 (BM25 full-text ranking)** over JSON-RPC 2.0 stdio.  
> 🇧🇷 **Servidor MCP (Model Context Protocol) com zero dependências** que dá memória persistente entre sessões para agentes de IA usando **SQLite FTS5 (ranking BM25)** via JSON-RPC 2.0 stdio.

## Why?
Most agent memory servers require Docker, vector databases, or dozens of pip packages. `mcp-sqlite-memory` is a **single pure-Python stdlib file** that starts in milliseconds and works immediately with **Claude Desktop, Cursor, Claude Code, Windsurf, and Antigravity**.

## Exposed MCP Tools
- `memory_store` — Store or upsert a memory with optional `key`, `tags`, and `importance` (`1–5`).
- `memory_search` — Full-text BM25 search via SQLite FTS5 with optional `tag` filter.
- `memory_delete` — Remove a memory by `id` or `key`.
- `memory_list_tags` — List all memory tags with counts.

## Plug Into Any MCP Client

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

## Run Tests
```bash
python -m unittest discover -s tests -v
```

## License
MIT — Copyright (c) 2026 Caddinsk.

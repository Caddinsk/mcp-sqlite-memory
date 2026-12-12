#!/usr/bin/env python3
"""mcp-sqlite-memory — Zero-dependency Model Context Protocol (MCP) server for persistent AI agent memory.

Uses pure Python 3 standard library + SQLite FTS5 (BM25 ranking) over JSON-RPC 2.0 stdio.
Compatible with Claude Desktop, Cursor, Windsurf, Claude Code, Antigravity, and any MCP client.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "mcp-sqlite-memory"
SERVER_VERSION = "1.0.0"


class MemoryStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key TEXT UNIQUE,
                content TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '',
                importance INTEGER NOT NULL DEFAULT 3,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                key, content, tags,
                content='memories',
                content_rowid='id'
            )
            """
        )
        cur.executescript(
            """
            CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                INSERT INTO memories_fts(rowid, key, content, tags)
                VALUES (new.id, coalesce(new.key, ''), new.content, new.tags);
            END;
            CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                INSERT INTO memories_fts(memories_fts, rowid, key, content, tags)
                VALUES ('delete', old.id, coalesce(old.key, ''), old.content, old.tags);
            END;
            CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                INSERT INTO memories_fts(memories_fts, rowid, key, content, tags)
                VALUES ('delete', old.id, coalesce(old.key, ''), old.content, old.tags);
                INSERT INTO memories_fts(rowid, key, content, tags)
                VALUES (new.id, coalesce(new.key, ''), new.content, new.tags);
            END;
            """
        )
        self.conn.commit()

    def store(
        self,
        content: str,
        key: Optional[str] = None,
        tags: Optional[List[str]] = None,
        importance: int = 3,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        tag_str = ",".join(sorted({t.strip().lower() for t in (tags or []) if t.strip()}))
        imp = max(1, min(5, int(importance)))
        cur = self.conn.cursor()

        if key:
            cur.execute("SELECT id FROM memories WHERE key = ?", (key,))
            row = cur.fetchone()
            if row:
                cur.execute(
                    "UPDATE memories SET content = ?, tags = ?, importance = ?, updated_at = ? WHERE id = ?",
                    (content, tag_str, imp, now, row["id"]),
                )
                self.conn.commit()
                return self.get_by_id(row["id"])  # type: ignore[return-value]

        cur.execute(
            "INSERT INTO memories (key, content, tags, importance, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (key, content, tag_str, imp, now, now),
        )
        self.conn.commit()
        return self.get_by_id(cur.lastrowid)  # type: ignore[arg-type, return-value]

    def get_by_id(self, mem_id: int) -> Optional[Dict[str, Any]]:
        row = self.conn.execute("SELECT * FROM memories WHERE id = ?", (mem_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    def search(self, query: str, tag: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        lim = max(1, min(50, int(limit)))
        clean_q = query.strip()
        if not clean_q:
            if tag:
                rows = self.conn.execute(
                    "SELECT * FROM memories WHERE ',' || tags || ',' LIKE ? ORDER BY importance DESC, updated_at DESC LIMIT ?",
                    (f"%,{tag.strip().lower()},%", lim),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    "SELECT * FROM memories ORDER BY importance DESC, updated_at DESC LIMIT ?",
                    (lim,),
                ).fetchall()
            return [self._row_to_dict(r) for r in rows]

        # Build safe FTS5 prefix query
        tokens = [t.replace('"', "") for t in clean_q.split() if t.strip()]
        fts_query = " OR ".join(f'"{t}"*' for t in tokens)

        sql = """
            SELECT m.*, bm25(memories_fts) AS rank
            FROM memories_fts
            JOIN memories m ON m.id = memories_fts.rowid
            WHERE memories_fts MATCH ?
        """
        params: List[Any] = [fts_query]
        if tag:
            sql += " AND ',' || m.tags || ',' LIKE ?"
            params.append(f"%,{tag.strip().lower()},%")
        sql += " ORDER BY rank, m.importance DESC LIMIT ?"
        params.append(lim)

        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def delete(self, mem_id: Optional[int] = None, key: Optional[str] = None) -> bool:
        cur = self.conn.cursor()
        if mem_id is not None:
            cur.execute("DELETE FROM memories WHERE id = ?", (int(mem_id),))
        elif key:
            cur.execute("DELETE FROM memories WHERE key = ?", (key,))
        else:
            return False
        self.conn.commit()
        return cur.rowcount > 0

    def list_tags(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for row in self.conn.execute("SELECT tags FROM memories WHERE tags != ''"):
            for tag in row["tags"].split(","):
                t = tag.strip()
                if t:
                    counts[t] = counts.get(t, 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))

    def close(self) -> None:
        self.conn.close()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "key": row["key"],
            "content": row["content"],
            "tags": [t for t in row["tags"].split(",") if t],
            "importance": row["importance"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }


TOOLS_SPEC = [
    {
        "name": "memory_store",
        "description": "Store or update a persistent memory entry with optional key, tags, and importance (1-5).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Fact, decision, preference, or snippet to remember"},
                "key": {"type": "string", "description": "Optional unique key to upsert an existing memory"},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "Optional categorization tags"},
                "importance": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3},
            },
            "required": ["content"],
        },
    },
    {
        "name": "memory_search",
        "description": "Search persistent memories using SQLite FTS5 BM25 full-text ranking and optional tag filtering.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords to search (empty string lists most important/recent)"},
                "tag": {"type": "string", "description": "Optional tag filter"},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "memory_delete",
        "description": "Delete a memory entry by numeric id or unique key.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "key": {"type": "string"},
            },
        },
    },
    {
        "name": "memory_list_tags",
        "description": "List all tags currently stored in memory with their item counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class MCPServer:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def handle_request(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = req.get("method", "")
        req_id = req.get("id")
        params = req.get("params") or {}

        # Notifications have no id and expect no response
        if req_id is None:
            return None

        try:
            if method == "initialize":
                return self._ok(
                    req_id,
                    {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    },
                )
            if method == "ping":
                return self._ok(req_id, {})
            if method == "tools/list":
                return self._ok(req_id, {"tools": TOOLS_SPEC})
            if method == "tools/call":
                name = params.get("name", "")
                args = params.get("arguments") or {}
                result = self._call_tool(name, args)
                return self._ok(
                    req_id,
                    {
                        "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}],
                        "isError": False,
                    },
                )
            return self._err(req_id, -32601, f"Method not found: {method}")
        except Exception as exc:
            return self._err(req_id, -32000, str(exc))

    def _call_tool(self, name: str, args: Dict[str, Any]) -> Any:
        if name == "memory_store":
            return self.store.store(
                content=str(args["content"]),
                key=args.get("key"),
                tags=args.get("tags"),
                importance=int(args.get("importance", 3)),
            )
        if name == "memory_search":
            return self.store.search(
                query=str(args.get("query", "")),
                tag=args.get("tag"),
                limit=int(args.get("limit", 10)),
            )
        if name == "memory_delete":
            deleted = self.store.delete(mem_id=args.get("id"), key=args.get("key"))
            return {"deleted": deleted}
        if name == "memory_list_tags":
            return self.store.list_tags()
        raise ValueError(f"Unknown tool: {name}")

    @staticmethod
    def _ok(req_id: Any, result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    @staticmethod
    def _err(req_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    def serve_stdio(self) -> None:
        for line in sys.stdin:
            raw = line.strip()
            if not raw:
                continue
            try:
                req = json.loads(raw)
            except json.JSONDecodeError as exc:
                resp = self._err(None, -32700, f"Parse error: {exc}")
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
                continue

            resp = self.handle_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()


def main() -> int:
    default_db = os.environ.get("MCP_MEMORY_DB", str(Path.home() / ".mcp-sqlite-memory" / "memory.db"))
    parser = argparse.ArgumentParser(description="Zero-dependency MCP server for persistent AI agent memory.")
    parser.add_argument("--db", default=default_db, help="Path to SQLite database file")
    args = parser.parse_args()

    store = MemoryStore(args.db)
    try:
        MCPServer(store).serve_stdio()
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

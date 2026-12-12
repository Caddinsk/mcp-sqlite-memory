import json
import unittest

from server import MCPServer, MemoryStore


class MCPMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = MemoryStore(":memory:")
        self.server = MCPServer(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_mcp_initialize_and_list_tools(self) -> None:
        init = self.server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertIsNotNone(init)
        self.assertIn("protocolVersion", init["result"])

        tools = self.server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [t["name"] for t in tools["result"]["tools"]]
        self.assertEqual(names, ["memory_store", "memory_search", "memory_delete", "memory_list_tags"])

    def test_store_upsert_search_tags_and_delete(self) -> None:
        # Store two memories
        r1 = self.server.handle_request({
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "memory_store",
                "arguments": {
                    "key": "arch-db",
                    "content": "Primary database is PostgreSQL 16 with pgvector embeddings",
                    "tags": ["architecture", "database"],
                    "importance": 5,
                },
            },
        })
        saved = json.loads(r1["result"]["content"][0]["text"])
        self.assertEqual(saved["key"], "arch-db")

        # Upsert same key
        self.store.store("Primary database migrated to SQLite FTS5 for edge", key="arch-db", tags=["architecture", "sqlite"], importance=5)
        self.store.store("User prefers concise dark UI responses", key="pref-ui", tags=["preferences"], importance=4)

        # FTS5 search
        s_resp = self.server.handle_request({
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {"name": "memory_search", "arguments": {"query": "SQLite FTS5", "limit": 5}},
        })
        hits = json.loads(s_resp["result"]["content"][0]["text"])
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["key"], "arch-db")

        # List tags
        tags = self.store.list_tags()
        self.assertEqual(tags["sqlite"], 1)
        self.assertEqual(tags["preferences"], 1)

        # Delete by key
        self.assertTrue(self.store.delete(key="pref-ui"))
        self.assertEqual(len(self.store.search("concise")), 0)


if __name__ == "__main__":
    unittest.main()

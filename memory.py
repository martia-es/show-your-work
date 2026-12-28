"""Shared memory (Meko), in two notebooks. Never balances.

rules      only the bank writes here (seed and the dashboard). What a customer types can never become a rule.
customers  what customers say, and the decisions a bank employee takes about their requests.
"""
import asyncio
import base64
import json
import os
import re
from contextlib import asynccontextmanager
from datetime import date

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from telemetry import as_text, step

AGENT_ID, EMPLOYEE = "bank-assistant", "branch-employee"
MAX_DISTANCE = 0.62  # measured: the right passage comes at about 0.54, unrelated ones from 0.67
PERSONAL = re.compile(r'("user_(?:email|name)": )"(?:[^"\\]|\\.)*"')  # the Meko account owner
FROM = re.compile(r"^Policy: \[from (\d{4}-\d{2}-\d{2})\] ")


def starts(text: str) -> str:
    """The day a scheduled rule starts, or an empty string."""
    found = FROM.match(text)
    return found.group(1) if found else ""


def used(item: dict, source: str) -> dict:
    """One memory as the agents and the traces see it."""
    text = item.get("memory") or item.get("data") or item.get("text", "")
    meta = item.get("metadata") or {}
    if source == "customers":
        source = "decision" if item.get("agent_id") == EMPLOYEE else "customer"
    return {"id": item.get("id", ""), "text": text, "source": source, "replaces": meta.get("replaces", ""),
            "score": item.get("raw_similarity_score") or item.get("score"), "agent": item.get("agent_id", ""),
            "updated": item.get("updated_at") or item.get("created_at", "")}


def line(memory: dict) -> str:
    """How a memory is written into an agent's context: the label says how far it can be trusted."""
    label = {"customer": "Customer said (not a rule): ", "decision": "Bank decision: ", "document": "Bank document: "}
    return label.get(memory["source"], "") + memory["text"]


class Meko:
    def __init__(self, session, datapack_id: str, customers_id: str):
        self.session, self.datapack_id, self.customers_id = session, datapack_id, customers_id
        self.conversation_id = self.customer_conversation = ""

    async def _call(self, tool: str, **args) -> dict:
        args.setdefault("datapack_id", self.datapack_id)
        with step(f"meko {tool}", **{"input.value": as_text(args)}) as span:
            result = await self.session.call_tool(tool, args)
            text = "".join(c.text for c in result.content if c.type == "text")
            span.set_attribute("output.value", PERSONAL.sub(r'\1"[hidden]"', text))
            data = json.loads(text) if text.startswith("{") else {"error": text}
            if result.isError or "error" in data:
                raise RuntimeError(f"Meko {tool} failed: {text[:300]}")
            return data

    async def start(self) -> None:
        self.conversation_id = (await self._call("conversation_create", agent_id=AGENT_ID, title="Bank chat"))["id"]

    async def add(self, text: str, metadata: dict | None = None, notebook: str = "", agent_id: str = AGENT_ID) -> None:
        await self._call("memory_add", agent_id=agent_id, conversation_id=self.conversation_id, text=text,
                         datapack_id=notebook or self.datapack_id, **({"metadata": as_text(metadata)} if metadata else {}))

    async def update(self, memory_id: str, text: str) -> None:
        """Overwrite one rule: every agent gets the new text the next time it searches."""
        await self._call("memory_update", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                         memory_id=memory_id, text=text)

    async def rules(self, query: str, limit: int = 5) -> list[dict]:
        """The rules in force today that match. context_search also feeds Meko's self-learning log."""
        data = await self._call("context_search", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                                query=query, limit=limit + 3, force_source="memory")
        found = [used(m, "rules") for m in data["results"]["memory"] or []]
        found = [m for m in found if m["text"].startswith("Policy:") and starts(m["text"]) <= date.today().isoformat()]
        replaced = {m["replaces"] for m in found}
        return [m for m in found if m["id"] not in replaced][:limit]

    async def about_customer(self, query: str) -> list[dict]:
        data = await self._call("memory_search", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                                query=query, limit=3, datapack_id=self.customers_id)
        return [used(m, "customers") for m in data["results"]]

    async def documents(self, query: str) -> list[dict]:
        """Passages of the bank's documents. An answer without them is still an answer."""
        try:
            data = await self._call("knowledgebase_search", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                                    query=query, limit=2)
        except RuntimeError:
            return []  # the error stays in the trace
        out = []
        for item in data.get("results", []):
            # a search always returns something. The reranker scores Spanish questions as zero, so the distance decides
            if item["distance"] <= MAX_DISTANCE:
                out.append({"id": str(item.get("id", "")), "text": item["chunk_text"], "source": "document", "replaces": "",
                            "score": round(1 - item["distance"], 3), "agent": "", "updated": ""})
        return out

    async def search(self, query: str, documents: bool = False) -> list[dict]:
        searches = [self.rules(query), self.about_customer(query)] + ([self.documents(query)] if documents else [])
        return [memory for found in await asyncio.gather(*searches) for memory in found]  # at once: one wait, not three

    async def everything(self, notebook: str = "") -> list[dict]:
        """All that Meko holds in one notebook."""
        found, page = [], 1
        while True:
            data = await self._call("memory_get_all", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                                    page=page, page_size=100, datapack_id=notebook or self.datapack_id)
            found += data["memories"]
            if page >= data.get("total_pages", 1):
                return found
            page += 1

    async def snapshot(self) -> None:
        """Records what both notebooks hold, which is what the Shared memory page shows."""
        with step("memory snapshot") as span:
            held = [used(m, "rules") for m in await self.everything() if (m.get("data") or "").startswith("Policy:")]
            held += [used(m, "customers") for m in await self.everything(self.customers_id)]
            span.set_attribute("output.value", as_text(held))

    async def remember_turn(self, question: str, answer: str) -> None:
        """Meko reads the turn and keeps what is worth remembering about the customer."""
        if not self.customer_conversation:
            self.customer_conversation = (await self._call("conversation_create", agent_id=AGENT_ID,
                                                           title="Customer chat", datapack_id=self.customers_id))["id"]
        await self._call("conversation_add_message", agent_id=AGENT_ID, conversation_id=self.customer_conversation,
                         input=question, output=answer, datapack_id=self.customers_id)

    async def archive(self, name: str, content: bytes) -> dict:
        """Keeps a file as it is in Meko and returns its fingerprint."""
        return await self._call("artifact_put", agent_id=EMPLOYEE, conversation_id=self.conversation_id,
                                filename=name, content_base64=base64.b64encode(content).decode(),
                                content_type="text/markdown")


@asynccontextmanager
async def connect():
    """A new conversation on the Meko notebooks named in the environment."""
    headers = {"Authorization": f"Bearer {os.environ['MEKO_API_KEY']}"}
    async with streamablehttp_client("https://mcp.mekodata.ai/mcp", headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            memory = Meko(session, os.environ["MEKO_DATAPACK_ID"], os.environ["MEKO_CUSTOMER_DATAPACK_ID"])
            await memory.start()
            yield memory

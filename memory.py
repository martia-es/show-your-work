"""Shared memory (Meko): the rules and what is remembered about the customer. Never balances."""
import json
import os
import re
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from telemetry import as_text, step

AGENT_ID = "bank-assistant"
PERSONAL = re.compile(r'("user_(?:email|name)": )"(?:[^"\\]|\\.)*"')  # the Meko account owner


class Meko:
    def __init__(self, session, datapack_id: str):
        self.session, self.datapack_id, self.conversation_id = session, datapack_id, ""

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

    async def add(self, text: str) -> None:
        await self._call("memory_add", agent_id=AGENT_ID, conversation_id=self.conversation_id, text=text)

    async def update(self, memory_id: str, text: str) -> None:
        """Overwrite one memory: every agent gets the new text the next time it searches."""
        await self._call("memory_update", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                         memory_id=memory_id, text=text)

    async def search(self, query: str) -> list[str]:
        data = await self._call("memory_search", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                                query=query, limit=5)
        return [m["memory"] for m in data["results"]]

    async def everything(self) -> list[str]:
        """All that Meko holds in this notebook: the rules and what it decided to remember by itself."""
        found, page = [], 1
        while True:
            data = await self._call("memory_get_all", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                                    page=page, page_size=100)
            found += [m["data"] for m in data["memories"]]
            if page >= data.get("total_pages", 1):
                return found
            page += 1

    async def remember_turn(self, question: str, answer: str) -> None:
        """Meko reads the turn and keeps what is worth remembering about the customer."""
        await self._call("conversation_add_message", agent_id=AGENT_ID, conversation_id=self.conversation_id,
                         input=question, output=answer)


@asynccontextmanager
async def connect():
    """A new conversation on the Meko notebook named in the environment."""
    headers = {"Authorization": f"Bearer {os.environ['MEKO_API_KEY']}"}
    async with streamablehttp_client("https://mcp.mekodata.ai/mcp", headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            memory = Meko(session, os.environ["MEKO_DATAPACK_ID"])
            await memory.start()
            yield memory

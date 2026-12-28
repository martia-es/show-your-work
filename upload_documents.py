"""Puts the bank's documents (docs/*.md) in the Meko knowledge base of the rules notebook: python upload_documents.py"""
import asyncio
import base64
import hashlib
from pathlib import Path

import httpx

from main import load_env
from memory import connect

DOCS = Path(__file__).parent / "docs"


async def main() -> None:
    load_env()
    async with connect() as memory:
        for file in sorted(DOCS.glob("*.md")):
            data = file.read_bytes()
            slot = await memory._call("knowledgebase_upload_document", filename=file.name, size=len(data),
                                      content_hash=hashlib.sha256(data).hexdigest(), conversation_id=memory.conversation_id,
                                      content_head_base64=base64.b64encode(data[:3072]).decode())
            if slot.get("already_uploaded"):
                print(f"{file.name}: already there")
                continue
            async with httpx.AsyncClient() as http:
                (await http.post(slot["url"], data=slot["fields"], files={"file": (file.name, data)})).raise_for_status()
            print(f"{file.name}: uploaded, Meko indexes it on its own")
        for _ in range(20):  # indexing takes a while
            found = await memory.documents("certificate of account ownership")
            if found:
                print("searchable:", found[0]["text"][:100].replace("\n", " "))
                return
            await asyncio.sleep(6)
        print("Not searchable yet: try again in a few minutes.")


if __name__ == "__main__":
    asyncio.run(main())

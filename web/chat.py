"""The chat of the dashboard: the same turn as in the terminal, answered with buttons instead of y/n.

A chat keeps one connection to Meko open, so it lives in its own thread; the web talks to it through two queues.
"""
import asyncio
import threading
from queue import Empty, Queue

from langchain_core.messages import AIMessage, HumanMessage

from bank import Bank
from main import describe, show_learned, turn
from memory import connect


class Chat:
    def __init__(self, open_memory=connect):
        self.open_memory, self.lock = open_memory, threading.Lock()
        self.bank, self.history = Bank(), []
        self.conversation_id, self.error = "", ""
        self.pending = None  # (message, what needs a yes, what the bank said) while the customer decides
        self.inbox = self.outbox = None

    def send(self, message: str) -> None:
        with self.lock:
            if self.pending or not message:
                return
            if not self.inbox:
                self.inbox, self.outbox, self.history = Queue(), Queue(), []
                threading.Thread(target=asyncio.run, args=(self._talk(self.inbox, self.outbox),), daemon=True).start()
            self.message, self.error = message, ""
            self.inbox.put(message)
            self._wait()

    def confirm(self, yes: bool) -> None:
        with self.lock:
            if not self.pending:
                return
            self.pending = None
            self.inbox.put(yes)
            self._wait()

    def new(self) -> None:
        """Ends the chat, which also records what Meko holds now."""
        with self.lock:
            if self.pending:
                return
            if self.inbox:
                self.inbox.put(None)
                self._wait()
            self.conversation_id, self.error = "", ""

    def _wait(self) -> None:
        try:
            kind, value = self.outbox.get(timeout=120)
        except Empty:
            kind, value = "error", "No answer after two minutes."
        if kind == "confirm":
            self.pending = (self.message, *value)
        elif kind in ("closed", "error"):
            self.inbox = None
            self.error = value or ""

    async def _talk(self, inbox: Queue, outbox: Queue) -> None:
        try:
            async with self.open_memory() as memory:
                self.conversation_id = memory.conversation_id

                async def confirm(action: dict, answer: str) -> bool:
                    outbox.put(("confirm", (describe(action), answer)))
                    return await asyncio.to_thread(inbox.get)

                while (message := await asyncio.to_thread(inbox.get)) is not None:
                    answer = await turn(message, self.bank, memory, self.history, confirm)
                    self.history += [HumanMessage(message), AIMessage(answer)]
                    outbox.put(("done", None))
                await show_learned(memory)
            outbox.put(("closed", None))
        except Exception as error:
            print(repr(error))
            outbox.put(("error", "The chat stopped: see data/web.log. Send a message to start again."))

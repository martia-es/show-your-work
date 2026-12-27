"""Checks the parts that code controls. The model and the memory are fakes."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from agents.team import handle, perform
from bank import Bank


class FakeMemory:
    async def search(self, query):
        return []


BIZUM = {"name": "send_bizum", "phone": "600000001", "amount": 20}


class TeamTest(unittest.TestCase):
    def test_nothing_is_sent_without_a_yes(self):
        bank = Bank()
        perform(BIZUM, bank, confirmed=False)
        self.assertEqual(1250.00, bank.balance)

    def test_confirmed_bizum_changes_the_balance(self):
        bank = Bank()
        perform(BIZUM, bank, confirmed=True)
        self.assertEqual(1230.00, bank.balance)

    def test_bank_refuses_bad_amounts(self):
        bank = Bank()
        for amount in (-5, 0, 5000, float("nan")):
            perform({**BIZUM, "amount": amount}, bank, confirmed=True)
        self.assertEqual(1250.00, bank.balance)

    def test_advisor_cannot_send_money(self):
        with patch("agents.reception.route", AsyncMock(return_value="advisor")), \
                patch("agents.advisor.run", AsyncMock(return_value=("ok", BIZUM))):
            trace = asyncio.run(handle("hi", Bank(), FakeMemory(), []))
        self.assertIsNone(trace["action"])


if __name__ == "__main__":
    unittest.main()

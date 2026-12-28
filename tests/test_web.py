import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import patch

from web import chat, views
from web.traces import compare, turns


def span(name, span_id, parent=None, **attributes):
    return {"name": name, "id": span_id, "trace": "0xabc", "parent_id": parent, "status": {},
            "start_time": "2027-01-01T10:00:00Z", "end_time": "2027-01-01T10:00:01Z", "attributes": attributes}


class WebTest(unittest.TestCase):
    def test_a_turn_is_rebuilt_and_escaped(self):
        found = turns([span("turn", "1", **{"input.value": "<script>x</script>", "output.value": "no"}),
                       span("bank action", "2", "1", **{"customer.confirmed": False, "output.value": "Cancelled"})])
        self.assertEqual("ok", found[0]["state"])
        for html in (views.overview(found), views.detail(found[0], ""), views.detail(found[0], "2")):
            self.assertNotIn("<script>", html)

    def test_comparison_counts_only_complete_pairs(self):
        base = {"state": "ok", "run": 0, "seconds": 1.0, "tokens": 10, "input_tokens": 8, "output_tokens": 2, "id": "x"}
        rows = [{**base, "case": 0, "backend": "none", "correct": True}, {**base, "case": 0, "backend": "meko", "correct": False},
                {**base, "case": 1, "backend": "none", "correct": True}]
        figures = compare(rows)
        self.assertEqual(1, figures["none"]["tasks"])
        self.assertEqual(0, figures["meko"]["quality"])
        self.assertIn("Without Meko", views.compare_page(figures, ["q0", "q1"]))

    def test_only_bank_rules_can_be_edited(self):
        held = [{"id": "1", "text": "Policy: a"}, {"id": "2", "text": "Likes <b>"}]
        html = views.memory_page(held)
        self.assertIn("/memory?edit=1", html)
        self.assertNotIn("edit=2", html)
        self.assertNotIn("<b>", views.memory_page(held, editing="2").split("<tbody>")[1])
        self.assertIn("<textarea", views.memory_page(held, editing="1"))

    def test_the_chat_waits_for_the_customer_before_acting(self):
        seen = []

        @asynccontextmanager
        async def memory():
            yield SimpleNamespace(conversation_id="c1")

        async def turn(message, bank, memory, history, confirm):
            seen.append(await confirm({"name": "send_bizum", "amount": 5, "phone": "600000001"}, "Ready"))
            return "Done"

        async def nothing(memory):
            pass

        with patch.object(chat, "turn", turn), patch.object(chat, "show_learned", nothing):
            talk = chat.Chat(memory)
            talk.send("bizum")
            self.assertEqual([], seen)
            self.assertIn('value="yes"', views.chat_page([], talk.pending))
            talk.send("ignored while a yes or no is pending")
            talk.confirm(False)
            self.assertEqual([False], seen)
            self.assertIsNone(talk.pending)
            talk.new()
            self.assertEqual("", talk.conversation_id)


if __name__ == "__main__":
    unittest.main()

import unittest
from contextlib import asynccontextmanager
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from web import actions, chat, pages, views
from web.quality import checks, figures
from replay import rules_on
from web.traces import compare, turns, when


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

    def test_only_bank_rules_can_be_edited_and_text_is_escaped(self):
        held = [{"id": "1", "text": "Policy: a", "source": "rules"}, {"id": "2", "text": "Likes <b>", "source": "customer"}]
        html = pages.memory_page(held, [], {}, [], None)
        self.assertIn("/memory?edit=1", html)
        self.assertNotIn("edit=2", html)
        self.assertNotIn("<b>", pages.memory_page(held, [], {}, [], None, editing="2").split("<tbody>")[1].split("</tbody>")[0].split("Likes")[1][:8])
        self.assertIn("<textarea", pages.memory_page(held, [], {}, [], None, editing="1"))

    def test_dates_from_meko_are_read(self):
        self.assertEqual(720620, when("2026-12-27T21:55:42.72062+00:00").microsecond)

    def test_a_rule_must_be_complete(self):
        self.assertEqual("Policy: [from 2099-01-01] x", actions.rule_text("Policy: x", "2099-01-01"))
        for bad in ("no prefix", "Policy: at most [ ] euros"):
            with self.assertRaises(ValueError):
                actions.rule_text(bad, "")

    def test_the_time_machine_reads_the_rules_of_that_day(self):
        change = {"when": "2027-01-10T10:00:00Z", "before": "Policy: 1000", "after": "Policy: 500"}
        held = [{"id": "1", "text": "Policy: 500", "source": "rules", "replaces": ""},
                {"id": "2", "text": "Policy: [from 2027-02-01] 300", "source": "rules", "replaces": "1"}]
        for day, expected in (("2027-01-05", "Policy: 1000"), ("2027-01-20", "Policy: 500"), ("2027-02-02", "Policy: [from 2027-02-01] 300")):
            self.assertEqual([expected], rules_on(date.fromisoformat(day), ["Policy: 500"], [change], held))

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

    def test_quality_checks_flag_what_went_wrong(self):
        self.assertEqual({1000.0, 0.5, 1250.0, 6.9}, figures("1.000 euros, 0,50, 1,250.00 and 6.9%"))
        turn = {"spans": [], "agent": "advisor", "question": "max?", "bank_data": "", "result": "", "proposed": "",
                "memories": ["Policy: at most 1000 euros"], "used": [], "backend": "meko", "answer": "The maximum is 1.000 euros", "seconds": 1.0}
        self.assertEqual({"ok"}, {state for _, state, _ in checks(turn, set())})
        bad = checks({**turn, "answer": "The maximum is 3000 euros"}, set(), "bad")
        self.assertEqual([("Figures", "warn"), ("Customer", "fail")], [(n, s) for n, s, _ in bad if s != "ok"])


if __name__ == "__main__":
    unittest.main()

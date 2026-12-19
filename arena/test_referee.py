from copy import deepcopy
import unittest
from arena.referee import fingerprint, observable, rehearsal, score


class RefereeTests(unittest.TestCase):
    def test_controls_and_wrong_intermediate_even_when_final_matches(self):
        board, packet, submissions = rehearsal()
        task = board["tasks"]["public-toggle"]["model"]
        fault = packet["cases"]["public-toggle"][2]["model"]
        self.assertEqual(observable(task, "OC")[-1], observable(fault, "OC")[-1])
        self.assertNotEqual(observable(task, "OC"), observable(fault, "OC"))
        result = score(board, packet, submissions)
        self.assertEqual(result["result"], "valhalla-ab")
        self.assertEqual(result["false_controls"], {"main": 0, "valhalla-ab": 0})

    def test_tie_does_not_go_to_one_arm(self):
        board, packet, entries = rehearsal()
        entries[1]["decks"] = deepcopy(entries[0]["decks"])
        self.assertEqual(score(board, packet, entries)["result"], "tie")

    def test_requires_both_entries_exact_budget_and_pins(self):
        board, packet, entries = rehearsal()
        with self.assertRaisesRegex(ValueError, "two"):
            score(board, packet, entries[:1])
        x = deepcopy(entries)
        x[0]["decks"]["public-toggle"]["3"].append("C" * 12)
        with self.assertRaisesRegex(ValueError, "14 traces"):
            score(board, packet, x)
        x = deepcopy(entries)
        x[1]["commit"] = x[0]["commit"]
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            score(board, packet, x)

    def test_refuses_wrong_packet_or_mislabeled_control(self):
        board, packet, entries = rehearsal()
        packet["board"] = fingerprint({})
        with self.assertRaisesRegex(ValueError, "another board"):
            score(board, packet, entries)
        packet["board"] = fingerprint(board)
        packet["cases"]["public-toggle"][1]["family"] = None
        with self.assertRaisesRegex(ValueError, "wrong control label"):
            score(board, packet, entries)

    def test_final_cannot_use_single_toy_task(self):
        board, packet, entries = rehearsal()
        board["mode"] = "ragnarok"
        with self.assertRaisesRegex(ValueError, "number of tasks"):
            score(board, packet, entries)


if __name__ == "__main__":
    unittest.main()

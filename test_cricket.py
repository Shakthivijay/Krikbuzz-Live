import random
import unittest
from copy import deepcopy

from cricket import advance, fresh, hydrate


def play(state, results):
    for result in results:
        advance(state, result)
    return state


class ScoringTests(unittest.TestCase):
    def test_wide_opens_over_without_changing_strike(self):
        s = advance(fresh(), "Wd")
        self.assertTrue(s["started"])
        self.assertEqual(s["overs"], "0.0")
        self.assertEqual(s["rate"], 0)
        self.assertEqual(s["crease"], ["Arun", "Ravi"])
        self.assertEqual(s["bat"]["Arun"], [0, 0, 0, 0])
        self.assertEqual(s["bowl"]["Avi"], [0, 1, 0, 0])
        self.assertEqual(s["partnership"], [1, 0])

        play(s, "142063")
        self.assertEqual(s["bat"]["Arun"], [1, 1, 0, 0])
        self.assertEqual(s["bat"]["Ravi"], [15, 5, 1, 1])
        self.assertEqual(s["bowl"]["Avi"], [6, 17, 0, 1])
        self.assertEqual(s["partnership"], [17, 6])
        self.assertEqual(s["rate"], 17)
        self.assertEqual(s["crease"], ["Ravi", "Arun"])  # odd run + end change
        self.assertFalse(s["started"])
        self.assertEqual(s["nextBowler"], "Aadi")

        advance(s, "Wd")
        self.assertTrue(s["started"])
        self.assertEqual(s["over"], 2)
        self.assertEqual(s["recent"], ["Wd"])
        self.assertEqual(s["overTotals"], [17, 1])
        self.assertEqual(s["extras"], 2)
        self.assertEqual(s["rate"], 18)

    def test_wicket_ends_stand_and_sixth_ball_changes_ends(self):
        s = play(fresh(), "12004W")
        self.assertEqual(s["fall"], [[7, "1.0", "Ravi"]])
        self.assertEqual(s["bowl"]["Avi"], [6, 7, 1, 3])
        self.assertEqual(s["bat"]["Ravi"], [6, 5, 1, 0])
        self.assertEqual(s["partnership"], [0, 0])
        self.assertEqual(s["crease"], ["Arun", "Dev"])
        play(s, "W1")
        self.assertEqual(s["fall"][-1], [7, "1.1", "Arun"])
        self.assertEqual(s["partnership"], [1, 1])
        self.assertEqual(s["crease"], ["Dev", "Jai"])

    def test_all_out_and_no_twelfth_batter(self):
        s = play(fresh(), "W" * 10)
        self.assertTrue(s["done"])
        self.assertEqual(len(s["bat"]), 11)
        self.assertEqual(s["crease"], [])
        self.assertIsNone(s["nextBowler"])
        self.assertIsNone(s["resultText"])
        with self.assertRaises(ValueError):
            advance(s, "0")

    def test_chase_rate_and_result(self):
        s = play(fresh(1, 2, 12), "416")
        self.assertEqual(s["need"], 1)
        self.assertEqual(s["remaining"], 117)
        self.assertEqual(s["requiredRate"], 0.05)
        advance(s, "Wd")
        self.assertTrue(s["done"])
        self.assertEqual(s["remaining"], 117)
        self.assertIsNone(s["requiredRate"])
        self.assertEqual(s["need"], 0)
        self.assertEqual(s["resultText"], "Mumbai won by 10 wickets")
        for target, margin in [(1, "Match tied"), (2, "Chennai won by 1 run")]:
            s = play(fresh(2, 2, target), "0" * 120)
            self.assertEqual(s["overs"], "20.0")
            self.assertEqual(s["remaining"], 0)
            self.assertEqual(s["resultText"], margin)
            self.assertEqual(list(s["bowl"].values()), [[24, 0, 0, 24]] * 5)
        s = play(fresh(3, 2, 1), "W" * 9 + "6")
        self.assertEqual(s["resultText"], "Mumbai won by 1 wicket")
        self.assertEqual(s["need"], 0)

    def test_scorecard_totals_for_every_delivery(self):
        rng = random.Random(42)
        for game in range(1, 7):
            target = None
            for innings in (1, 2):
                s = fresh(game, innings, target)
                while not s["done"]:
                    advance(s, rng.choice(list("000111122346W") + ["Wd"]))
                    self.assertEqual(s["runs"], sum(s["overTotals"]))
                    self.assertEqual(s["runs"], sum(b[0] for b in s["bat"].values()) + s["extras"])
                    self.assertEqual(s["legal"], sum(b[1] for b in s["bat"].values()))
                    self.assertEqual(s["legal"], sum(b[0] for b in s["bowl"].values()))
                    self.assertEqual(s["runs"], sum(b[1] for b in s["bowl"].values()))
                    self.assertEqual(s["wickets"], sum(b[2] for b in s["bowl"].values()))
                    self.assertEqual(s["wickets"], len(s["fall"]))
                    self.assertEqual(s["over"], len(s["overTotals"]))
                target = s["runs"] + 1

    def test_legacy_replay_preserves_metadata_and_can_continue(self):
        s = fresh(7, 2, 50)
        history = []
        for seq, result in enumerate(["Wd", "4", "1", "W", "6", "2", "1"], 500):
            advance(s, result)
            legacy = {k: s[k] for k in ("game", "innings", "target", "runs", "legal", "wickets", "result")}
            legacy.update(seq=seq, commentary="Stored line", bat={k: v[:2] for k, v in s["bat"].items()})
            history.append(legacy)
        original = deepcopy(history)
        restored = hydrate(iter(history))
        self.assertEqual(history, original)
        self.assertEqual(restored, {**s, "seq": 506, "commentary": "Stored line"})
        self.assertEqual(advance(restored, "3"), {**advance(s, "3"), "seq": 506})
        self.assertEqual(hydrate([]), {})
        with self.assertRaises(ValueError):
            hydrate(history[1:])


if __name__ == "__main__":
    unittest.main()

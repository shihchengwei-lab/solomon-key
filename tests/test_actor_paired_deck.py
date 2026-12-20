import unittest
from experiments.actor_fuzzing import paired_deck

class PairedDeckTest(unittest.TestCase):
    def test_only_both_halves_complete(self):
        model = {"start":0, "observe": {0:"empty",1:"full"},
                 "edges": {0:{"a":1,".":0},1:{"a":1,".":1}}}
        task = {"alphabet":".a","model":model}
        masks, pairs = paired_deck.obligations(task, ["a","aa","a."])
        self.assertEqual(len(pairs),1)
        self.assertNotEqual(masks["a"] & pairs[0], pairs[0])
        self.assertEqual(masks["aa"] & pairs[0], pairs[0])
        self.assertEqual(masks["a."], masks["a"])
        decks = [["a"] * 14, ["aa"] * 14]
        result = paired_deck.pick(task,decks,(1,6,2,2,4))
        self.assertEqual(len(result),14)
        self.assertIn("aa",result)
        self.assertEqual(result,paired_deck.pick(task,decks,(1,6,2,2,4)))

if __name__ == "__main__":
    unittest.main()

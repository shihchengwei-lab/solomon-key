import unittest
from experiments.actor_fuzzing import beam_deck

class BeamDeckTest(unittest.TestCase):
    def test_multiple_transitions(self):
        task={"alphabet":".abcd","model":{"start":0,"observe":{s:str(s) for s in range(4)},
          "edges":{s:{".":s,"a":s|1,"b":s|2,"c":s&~1,"d":s&~2} for s in range(4)}},
          "resources":{"a":"A","b":"B","c":"A","d":"B"},
          "resource_observations":{"A":{s:bool(s&1) for s in range(4)},
                                   "B":{s:bool(s&2) for s in range(4)}}}
        decks=[["a"]*14,["b"]*14]
        d=beam_deck.pick(task,decks,(1,6,2,2,4),7)
        self.assertEqual(len(d),14)
        self.assertTrue(all(0 < len(w) <= 12 for w in d))
        self.assertTrue(any(set(w) >= set("abc") or set(w) >= set("abd") for w in d))
        self.assertEqual(d,beam_deck.pick(task,decks,(1,6,2,2,4),7))

import unittest
from experiments.actor_fuzzing import strata_deck
from experiments.actor_fuzzing.compare import edges_seen

class StrataTest(unittest.TestCase):
    def test_pair_and_shared(self):
        def step(s,e):
            if e=="a": return s|1
            if e=="b": return s|2
            if e=="c" and s&3==3: return s|4
            return s
        task={"alphabet":".abc","model":{"start":0,"observe":{s:str(s) for s in range(8)},
          "edges":{s:{e:step(s,e) for e in ".abc"} for s in range(8)}},
          "resources":{"a":"A","b":"B","c":"A"},
          "resource_observations":{"A":{s:bool(s&1) for s in range(8)},
                                   "B":{s:bool(s&2) for s in range(8)}}}
        deck=strata_deck.plan_task(task,7)
        self.assertEqual(len(deck),14)
        self.assertTrue(all(0 < len(w)<=12 for w in deck))
        self.assertIn((3,"c"),edges_seen(task["model"],deck))
        self.assertIn((7,"c"),edges_seen(task["model"],deck))
        self.assertEqual(deck,strata_deck.plan_task(task,7))

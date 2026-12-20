import unittest
from experiments.actor_fuzzing import invariant_deck

class InvariantDeckTest(unittest.TestCase):
    def test_mixed_observables(self):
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
        deck=invariant_deck.plan_task(task, 5)
        self.assertEqual(len(deck),14)
        self.assertTrue(all(0<len(w)<=12 for w in deck))
        self.assertEqual(deck,invariant_deck.plan_task(task,5))

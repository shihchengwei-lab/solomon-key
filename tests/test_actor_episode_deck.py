import unittest
from experiments.actor_fuzzing import episode_deck

class EpisodeTests(unittest.TestCase):
    def test_budget_and_determinism(self):
        task={"alphabet":".abc","model":{"start":0,"observe":{0:"idle",1:"idle",2:"done"},
          "edges":{0:{".":0,"a":1,"b":0,"c":0},1:{".":1,"a":1,"b":2,"c":0},
                   2:{".":2,"a":1,"b":2,"c":0}}}}
        deck=episode_deck.plan_task(task,8)
        self.assertEqual(len(deck),14)
        self.assertTrue(all(0<len(w)<=12 for w in deck))
        self.assertEqual(deck,episode_deck.plan_task(task,8))

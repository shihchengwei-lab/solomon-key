import unittest
from experiments.actor_fuzzing import exact_deck

class ExactDeckTest(unittest.TestCase):
    def test_repeat_reapplies_mutation(self):
        model={"start":0,"observe":{0:"idle",1:"idle",2:"done"},
               "edges":{0:{"a":1,"b":0},1:{"a":2,"b":1},2:{"a":2,"b":2}}}
        fault=(0,"a",0)
        self.assertFalse(exact_deck.detects(model,"a",fault))
        self.assertTrue(exact_deck.detects(model,"aa",fault))
        self.assertEqual(exact_deck.shortest_tail(model,1,0,fault,"ab"),"a")
    def test_reference_retention(self):
        task={"alphabet":".ab","model":{"start":0,"observe":{0:"idle",1:"idle",2:"done"},
          "edges":{0:{".":0,"a":1,"b":0},1:{".":1,"a":2,"b":1},2:{".":2,"a":2,"b":0}}}}
        deck,base,best=exact_deck._pack(task,13)
        self.assertEqual(len(deck),14)
        self.assertTrue(all(0<len(w)<=12 for w in deck))
        self.assertEqual(base & ~best,0)

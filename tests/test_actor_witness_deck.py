import unittest
from experiments.actor_fuzzing.witness_deck import shortest_suffix

class WitnessTest(unittest.TestCase):
    def test_shortest_and_rejoin(self):
        model={"observe":{0:"same",1:"same",2:"different"},
               "edges":{0:{"a":2,"b":0},1:{"a":0,"b":0},2:{"a":2,"b":2}}}
        self.assertEqual(shortest_suffix(model,0,1,"ab"),"a")
        self.assertEqual(shortest_suffix(model,0,2,"ab"),"")
        self.assertIsNone(shortest_suffix(model,0,1,"b"))

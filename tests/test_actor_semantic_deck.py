import unittest
from experiments.actor_fuzzing import semantic_deck

class SemanticTests(unittest.TestCase):
    def test_pool_and_budget(self):
        task={"alphabet":".ab","model":{"start":0,"observe":{0:"idle",1:"idle",2:"done"},
          "edges":{0:{".":0,"a":1,"b":0},1:{".":1,"a":1,"b":2},2:{".":2,"a":1,"b":0}}}}
        deck=[["a"]*14,["ab"]*14]
        result=semantic_deck.pick(task,deck,(1,6,2,2,4))
        self.assertEqual(len(result),14)
        self.assertTrue(any("ab" in word for word in result))
        self.assertEqual(result,semantic_deck.pick(task,deck,(1,6,2,2,4)))

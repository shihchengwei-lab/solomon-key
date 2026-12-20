import unittest
from experiments.actor_fuzzing import constructive_deck

class ConstructiveTests(unittest.TestCase):
    def test_whole_deck(self):
        task={"alphabet":".ab","model":{"start":0,"observe":{i:i for i in range(4)},
          "edges":{s:{".":s,"a":s|1,"b":s|2} for s in range(4)}},
          "resources":{"a":"A","b":"B"}}
        left=["a"]*14
        right=["b"]*14
        result=constructive_deck.pick(task,[left,right],(1,6,2,2,4))
        self.assertEqual(len(result),14)
        self.assertTrue(any("a" in w and "b" in w for w in result))
        self.assertEqual(result,constructive_deck.pick(task,[left,right],(1,6,2,2,4)))

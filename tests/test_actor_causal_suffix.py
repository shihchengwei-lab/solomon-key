import unittest
from experiments.actor_fuzzing import causal_suffix

class CausalSuffixTests(unittest.TestCase):
    def test_tracking_prefix_and_rejoin(self):
        task={"model":{"start":0,"observe":{0:"idle",1:"idle",2:"done"},
              "edges":{0:{"a":1,"b":0,"c":0},1:{"a":1,"b":2,"c":0},
                       2:{"a":2,"b":2,"c":0}}}}
        state,pending=causal_suffix.unresolved(task,"a")
        self.assertEqual(state,1)
        self.assertTrue(any(fault==(0,"a",0) for fault,*_ in pending))
        self.assertEqual(causal_suffix.rank(task,"a",["cb","bc"]),"bc")
        self.assertFalse(any(fault==(0,"a",0) for fault,*_ in causal_suffix.unresolved(task,"ac")[1]))

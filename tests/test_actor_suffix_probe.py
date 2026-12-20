import unittest
from experiments.actor_fuzzing import suffix_probe

class SuffixProbeTest(unittest.TestCase):
    def test_separate_before_rejoin(self):
        task={"model":{"start":0,"observe":{0:"idle",1:"idle",2:"done"},
              "edges":{0:{"a":1,"b":0,"c":0},1:{"a":1,"b":2,"c":0},2:{"a":2,"b":2,"c":0}}}}
        self.assertEqual(suffix_probe.rank(task,"a",["cb","bc"]),"bc")
        self.assertIsNone(suffix_probe.rank(task,"a",[]))

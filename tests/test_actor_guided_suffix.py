import unittest
from experiments.actor_fuzzing import guided_suffix

class GuidedTest(unittest.TestCase):
    def test_pool(self):
        task={"alphabet":".abc","model":{"start":0,"observe":{0:"idle",1:"idle",2:"done"},
              "edges":{0:{".":0,"a":1,"b":0,"c":0},1:{".":1,"a":1,"b":2,"c":0},
                       2:{".":2,"a":2,"b":2,"c":0}}}}
        options=guided_suffix.pool(task,"a","cb",13,12)
        self.assertEqual(options[0],"cb")
        self.assertIn("bc",options)
        self.assertTrue(len(options)<=12 and all(len(w)==2 for w in options))
        self.assertEqual(options,guided_suffix.pool(task,"a","cb",13,12))
        self.assertEqual(["cb"],guided_suffix.pool(task,"a","cb",13,1))

import unittest
from experiments.actor_fuzzing import contract_deck

class ContractTests(unittest.TestCase):
    def test_rule_and_required_follow(self):
        task={"alphabet":".abc","model":{"start":0,"observe":{s:str(s) for s in range(4)},
          "edges":{0:{".":0,"a":1,"b":0,"c":0},1:{".":1,"a":1,"b":2,"c":0},
                   2:{".":2,"a":1,"b":2,"c":3},3:{".":3,"a":1,"b":2,"c":3}}},
          "functional_obligations":[{"id":"ready","before":[1],"events":"b","after":[2],
                                    "follow_events":"c","follow_effect":"change"}]}
        deck=contract_deck.plan_task(task,7)
        self.assertEqual(len(deck),14)
        self.assertTrue(any("abc" in w for w in deck))
        self.assertTrue(all(0<len(w)<=12 for w in deck))

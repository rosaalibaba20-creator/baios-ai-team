import unittest
import json
from unittest.mock import Mock
from four_role_product import (advance_product,approved_source,CORE_BASE,MISSION,PREDECESSOR,
    ROLES,SOURCE,SOURCE_CODE,TEST,TRUSTED_TEST,AUTHORIZATION)

class Ledger:
    def __init__(self):
        self.records={PREDECESSOR:{"state":"offline_passed"}}
        self.writes=[]
    def save(self,key,value):
        import copy
        self.records[key]=copy.deepcopy(value)
        self.writes.append(copy.deepcopy(value))
    def previous_finished(self,*owner):
        return True

class FourRoleProductTests(unittest.TestCase):
    def setUp(self):
        self.ledger=Ledger()
        self.publisher=Mock()
        self.publisher.publish_manifest.return_value={"pr":999,"head":"a"*40,"branch":"synthetic","url":"synthetic"}
        self.validate=Mock(return_value=(True,""))
        self.answers=[json.dumps("signed_integer_delta"),json.dumps(SOURCE_CODE),
            json.dumps(["negative_delta","zero_delta","positive_delta","reject_bool","reject_negative","reject_noninteger"]),
            json.dumps("approve")]
        self.provider=Mock(side_effect=self.answers)
    def advance(self, owner=None):
        return advance_product(self.ledger,self.publisher,owner or [1,1],None,CORE_BASE,"image",
                               self.provider,self.validate)
    def test_four_roles_and_exact_manifest(self):
        self.assertEqual(self.advance(),"awaiting_ci")
        self.assertEqual(self.provider.call_count,4)
        record=self.ledger.records[MISSION]
        self.assertEqual(record["authorization"],AUTHORIZATION)
        self.assertEqual(set(record["roles"]),set(ROLES))
        self.assertTrue(all(v["status"]=="passed" for v in record["roles"].values()))
        self.assertEqual(self.validate.call_args.args[1],{SOURCE:SOURCE_CODE,TEST:TRUSTED_TEST})
        self.publisher.observe_ci.return_value=("passed","synthetic")
        self.assertEqual(self.advance([2,1]),"passed")
        self.assertEqual(self.advance([3,1]),"passed")
        self.assertEqual(self.provider.call_count,4)
    def test_reservation_precedes_every_call(self):
        def invoke(*args,**kwargs):
            role=kwargs["call_id"].split("-")[-2].lower()
            self.assertEqual(self.ledger.records[MISSION]["roles"][role]["status"],"running")
            return self.answers[ROLES.index(role)]
        self.provider.side_effect=invoke
        self.assertEqual(self.advance(),"awaiting_ci")
    def test_one_correction_then_no_replay(self):
        self.provider.side_effect=["not json",*self.answers]
        self.assertEqual(self.advance(),"awaiting_ci")
        self.assertEqual(self.provider.call_count,5)
    def test_correction_cap(self):
        self.provider.side_effect=["bad",self.answers[0],"bad"]
        self.assertEqual(self.advance(),"quarantined")
        self.assertEqual(self.advance([2,1]),"quarantined")
        self.assertEqual(self.provider.call_count,3)
        self.publisher.prepare_manifest.assert_not_called()
    def test_uncertain_provider_never_replays(self):
        self.provider.side_effect=TimeoutError()
        self.assertEqual(self.advance(),"interrupted")
        self.assertEqual(self.advance([2,1]),"interrupted")
        self.assertEqual(self.provider.call_count,1)
    def test_prior_running_never_replays(self):
        self.ledger.records[MISSION]={"state":"generating","owner":[1,1],"base":CORE_BASE,
              "authorization":AUTHORIZATION,"roles":{"architect":{"status":"running","attempts":1}}}
        self.assertEqual(self.advance([2,1]),"interrupted")
        self.provider.assert_not_called()
    def test_validation_failure_blocks_publication(self):
        self.validate.return_value=(False,"failure")
        self.assertEqual(self.advance(),"quarantined")
        self.publisher.prepare_manifest.assert_not_called()
    def test_predecessor_and_source_policy(self):
        self.ledger.records.clear()
        self.assertEqual(self.advance(),"waiting_for_predecessor")
        self.provider.assert_not_called()
        self.assertTrue(approved_source(SOURCE_CODE))
        self.assertFalse(approved_source("import os\n"+SOURCE_CODE))
        self.assertFalse(approved_source(SOURCE_CODE.replace("current - previous","previous - current")))

    def test_explicit_rejection_is_terminal(self):
        self.provider.side_effect=[json.dumps("reject")]
        self.assertEqual(self.advance(),"quarantined")
        self.assertEqual(self.advance([2,1]),"quarantined")
        self.assertEqual(self.provider.call_count,1)
    def test_restart_cannot_spend_second_correction(self):
        self.ledger.records[MISSION]={"state":"generating","owner":[1,1],"base":CORE_BASE,
            "authorization":AUTHORIZATION,"roles":{
                "architect":{"status":"passed","attempts":2},
                "developer":{"status":"invalid","attempts":1}}}
        self.assertEqual(self.advance([2,1]),"quarantined")
        self.provider.assert_not_called()
    def test_invalid_manifest_harness_cannot_publish(self):
        self.provider.side_effect=[self.answers[0],json.dumps("import os"),json.dumps("import os")]
        self.assertEqual(self.advance(),"quarantined")
        self.publisher.prepare_manifest.assert_not_called()

    def test_queue_requires_first_exact_head_ci_before_second(self):
        from four_role_product import FIRST,SECOND,advance_queue
        self.assertEqual(advance_queue(self.ledger,self.publisher,[1,1],None,CORE_BASE,"image",
            self.provider,self.validate),(FIRST.id,"awaiting_ci"))
        self.assertEqual(self.provider.call_count,4)
        self.publisher.observe_ci.return_value=("awaiting_ci",None)
        self.assertEqual(advance_queue(self.ledger,self.publisher,[2,1],None,CORE_BASE,"image",
            self.provider,self.validate),(FIRST.id,"awaiting_ci"))
        self.publisher.observe_ci.return_value=("passed","synthetic")
        self.assertEqual(advance_queue(self.ledger,self.publisher,[3,1],None,CORE_BASE,"image",
            self.provider,self.validate),(FIRST.id,"passed"))
        second=[json.dumps(SECOND.decision),json.dumps(SECOND.source_code),
                json.dumps(list(SECOND.categories)),json.dumps("approve")]
        self.provider.side_effect=second
        self.assertEqual(advance_queue(self.ledger,self.publisher,[4,1],None,CORE_BASE,"image",
            self.provider,self.validate),(SECOND.id,"awaiting_ci"))
        self.assertEqual(self.provider.call_count,8)
        self.assertEqual(self.validate.call_args.args[1],{SECOND.source:SECOND.source_code,SECOND.test:SECOND.trusted_test})
        self.assertEqual(advance_queue(self.ledger,self.publisher,[5,1],None,CORE_BASE,"image",
            self.provider,self.validate),(SECOND.id,"passed"))
        self.assertEqual(advance_queue(self.ledger,self.publisher,[6,1],None,CORE_BASE,"image",
            self.provider,self.validate),("four-role-product-queue","passed"))
        self.assertEqual(self.provider.call_count,8)

    def test_failed_predecessor_blocks_second_and_no_new_charge(self):
        from four_role_product import FIRST,SECOND,advance_queue
        self.ledger.records[FIRST.id]={"state":"quarantined","base":CORE_BASE,"authorization":AUTHORIZATION}
        self.assertEqual(advance_queue(self.ledger,self.publisher,[1,1],None,CORE_BASE,"image",
            self.provider,self.validate),(FIRST.id,"quarantined"))
        self.assertNotIn(SECOND.id,self.ledger.records)
        self.provider.assert_not_called()

    def test_wrong_authorization_cannot_reconcile_ci_or_inherit_terminal_state(self):
        for state in ("awaiting_ci","ci_failed","passed","quarantined"):
            with self.subTest(state=state):
                self.ledger.records[MISSION]={"state":state,"base":CORE_BASE,"authorization":"other"}
                self.assertEqual(self.advance(),"head_changed")
        self.publisher.observe_ci.assert_not_called()
        self.provider.assert_not_called()

    def test_stale_passed_predecessor_never_unlocks_second_mission(self):
        from four_role_product import FIRST,SECOND,advance_queue
        self.ledger.records[FIRST.id]={"state":"passed","base":"stale","authorization":AUTHORIZATION}
        self.assertEqual(advance_queue(self.ledger,self.publisher,[1,1],None,CORE_BASE,"image",
            self.provider,self.validate),(FIRST.id,"head_changed"))
        self.assertNotIn(SECOND.id,self.ledger.records)
        self.provider.assert_not_called()

    def test_fully_completed_historical_queue_does_not_replay_after_core_moves(self):
        from four_role_product import FIRST, SECOND, advance_queue
        for task in (FIRST, SECOND):
            self.ledger.records[task.id] = {
                "state": "passed", "base": CORE_BASE, "authorization": AUTHORIZATION,
            }
        self.assertEqual(advance_queue(self.ledger, self.publisher, [1,1], None, "new-core", "image",
            self.provider, self.validate), ("four-role-product-queue", "historical_passed"))
        self.assertEqual(self.ledger.writes, [])
        self.assertEqual(self.publisher.mock_calls, [])
        self.provider.assert_not_called()
        self.validate.assert_not_called()

    def test_completed_historical_predecessor_does_not_unlock_unfinished_work_on_new_base(self):
        from four_role_product import FIRST, SECOND, advance_queue
        self.ledger.records[FIRST.id] = {
            "state": "passed", "base": CORE_BASE, "authorization": AUTHORIZATION,
        }
        for receipt in ({}, {"state": "generating", "base": CORE_BASE, "authorization": AUTHORIZATION}):
            with self.subTest(receipt=receipt):
                if receipt:
                    self.ledger.records[SECOND.id] = receipt
                self.assertEqual(advance_queue(self.ledger, self.publisher, [1,1], None, "new-core", "image",
                    self.provider, self.validate), (SECOND.id, "head_changed"))
        self.assertEqual(self.ledger.writes, [])
        self.assertEqual(self.publisher.mock_calls, [])
        self.provider.assert_not_called()

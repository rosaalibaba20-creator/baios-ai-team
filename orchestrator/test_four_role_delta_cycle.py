import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from four_role_delta_contract import (MISSION, CORE_BASE, ROLES, ARCH, REVIEW,
                                      TEST_RESULTS, REFERENCE, manifest, parse_role)
from four_role_delta_cycle import advance_delta

class Ledger:
    def __init__(self):
        self.records = {"shared-kernel-acceptance-v1": {"state":"offline_passed"}}
    def save(self, mission, record):
        import copy
        self.records[mission] = copy.deepcopy(record)

class FourRoleDeltaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.core = Path(self.temp.name)
        self.ledger = Ledger()
        self.publisher = Mock()
        self.publisher.publish_manifest.return_value = {"head":"a"*40,"branch":"candidate","pr":999,"url":"synthetic"}
        self.publisher.observe_ci.return_value = ("passed","synthetic-ci")
        self.validate = Mock(return_value=(True,""))
        self.provider = Mock(side_effect=[json.dumps(x) for x in (ARCH, REFERENCE, REVIEW, TEST_RESULTS)])
    def step(self, base=CORE_BASE):
        return advance_delta(self.ledger,self.publisher,[1,1],self.core,base,"image",self.provider,self.validate)
    def test_four_roles_validate_publish_reconcile_without_replay(self):
        for role in ROLES:
            self.assertEqual(self.step(),"role_progress")
            self.assertEqual(self.ledger.records[MISSION]["roles"][role]["status"],"passed")
        self.assertEqual(self.step(),"awaiting_core_branch")
        self.validate.assert_called_once()
        self.assertEqual(self.step(),"awaiting_ci")
        self.publisher.prepare_manifest.assert_called_once()
        self.publisher.publish_manifest.assert_called_once()
        self.assertEqual(self.step(),"passed")
        self.assertEqual(self.step(),"passed")
        self.assertEqual(self.provider.call_count,4)
        ids = [c.kwargs["call_id"] for c in self.provider.call_args_list]
        self.assertEqual(ids,["ROADMAP-DELTA-"+role.upper()+"-1" for role in ROLES])
    def test_retry_only_known_invalid_response(self):
        self.provider.side_effect = ["invalid",json.dumps(ARCH)]
        self.assertEqual(self.step(),"retry_roles")
        self.assertEqual(self.step(),"role_progress")
        self.assertEqual(self.provider.call_count,2)
    def test_ambiguous_failure_is_not_replayed(self):
        self.provider.side_effect = TimeoutError()
        self.assertEqual(self.step(),"interrupted")
        self.assertEqual(self.step(),"interrupted")
        self.provider.assert_called_once()
    def test_base_mismatch_blocks_provider(self):
        self.assertEqual(self.step("wrong"),"head_changed")
        self.provider.assert_not_called()
    def test_reject_unreviewed_source_and_bool_aliases(self):
        self.assertFalse(parse_role("developer",json.dumps(REFERENCE+"\nprint('bad')")))
        self.assertFalse(parse_role("tester",json.dumps([False,5,-7,"reject","reject","reject"])))
        self.assertTrue(parse_role("developer",json.dumps(REFERENCE)))
        self.assertEqual(len(manifest()),2)

"""Owner-authorized bounded four-role product queue, no arbitrary source execution.

Each role has a durable launch receipt; unknown paid outcomes never replay.
Only reviewed pure source and trusted tests can reach a Draft Core PR.
"""
import ast
import json
from migration_acceptance_contract import CORE_BASE
from sol_adapter import execute_synthetic
from isolated_validation import validate_isolated

AUTHORIZATION = "owner-2026-12-02-four-role-product-queue"
POLICY = {"live_execution_enabled": True, "cost_policy": "owner_authorized_no_per_call_cost_gate"}
ROLES = ("architect", "developer", "tester", "reviewer")
MISSION = "club-returning-delta-v1"
PREDECESSOR = "shared-kernel-acceptance-v1"
SOURCE = "src/domains/customer_club/returning_delta.py"
TEST = "tests/tests/test_baios_engineering_returning_delta.py"
SPEC = "Implement returning_delta(current, previous), exact nonnegative integers only (bool rejected), return current minus previous, raise ValueError('Invalid counts') otherwise. Pure Python, no imports, no other functions."
SOURCE_CODE = """def returning_delta(current, previous):
    if type(current) is not int or type(previous) is not int:
        raise ValueError('Invalid counts')
    if current < 0 or previous < 0:
        raise ValueError('Invalid counts')
    return current - previous
"""
TRUSTED_TEST = """import unittest
from domains.customer_club.returning_delta import returning_delta
class ReturningDeltaTests(unittest.TestCase):
    def test_valid(self):
        for a,b in [(0,0),(0,7),(9,2),(5,5),(10**30,1)]:
            self.assertEqual(returning_delta(a,b),a-b)
    def test_invalid(self):
        for a,b in [(-1,0),(0,-1),(True,0),(0,False),(1.2,0),(0,'3'),(None,0),(0,None)]:
            with self.assertRaises(ValueError):
                returning_delta(a,b)
"""
HARNESS = """from domains.customer_club.returning_delta import returning_delta
for a,b in [(0,0),(3,8),(8,3),(10**40,0)]:
    assert returning_delta(a,b)==a-b
for a,b in [(True,1),(1,False),(-5,0),(0,-5),(1.0,2),(0,[])]:
    try:
        returning_delta(a,b)
    except ValueError:
        continue
    raise AssertionError('Invalid counts accepted')
print('BAIOS_ACCEPTANCE_COMPLETED')
"""
def approved_source(raw):
    if not isinstance(raw,str) or len(raw)>2000:
        return False
    try:
        return ast.dump(ast.parse(raw),include_attributes=False)==ast.dump(ast.parse(SOURCE_CODE),include_attributes=False)
    except (SyntaxError,ValueError,RecursionError):
        return False

def prompt(role, correction=False):
    base = "Synthetic public product specification only. No real customer data, credentials, tools or external actions. "+SPEC+"\n"
    instructions = {
        "architect": "Return JSON string \"signed_integer_delta\" if signed integer difference correctly represents decline and growth; otherwise \"reject\".",
        "developer": "Architect selected signed_integer_delta. Return only JSON string containing Python source. Use exactly function returning_delta(current, previous), first if type(current) is not int or type(previous) is not int, then if current < 0 or previous < 0, each raise ValueError('Invalid counts'), then return current - previous. No docstring, comments or annotations.",
        "tester": "Developer source: "+SOURCE_CODE+"\nReturn JSON array exactly [\"negative_delta\",\"zero_delta\",\"positive_delta\",\"reject_bool\",\"reject_negative\",\"reject_noninteger\"] if all are necessary acceptance categories.",
        "reviewer": "Reviewed candidate source: "+SOURCE_CODE+"\nTester requested negative, zero, positive, bool, negative input and noninteger checks. Return JSON string \"approve\" only if implementation satisfies the spec and has no external effects, otherwise \"reject\"."
    }
    return base+instructions[role]+("\nPrevious completed response failed contract validation; correct format once." if correction else "")

def valid(role, raw):
    if not isinstance(raw,str) or len(raw)>4000:
        return False
    try:
        value=json.loads(raw)
    except (ValueError,TypeError,RecursionError):
        return False
    if role=="developer":
        return approved_source(value)
    if role=="architect":
        return value=="signed_integer_delta"
    if role=="tester":
        return value==["negative_delta","zero_delta","positive_delta","reject_bool","reject_negative","reject_noninteger"]
    return value=="approve"

def advance_product(ledger, publisher, owner, core, base, image,
                    provider=execute_synthetic, validate=validate_isolated):
    if base!=CORE_BASE:
        return "head_changed"
    if ledger.records.get(PREDECESSOR,{}).get("state")!="offline_passed":
        return "waiting_for_predecessor"
    previous=ledger.records.get(MISSION,{})
    state=previous.get("state")
    if state in ("awaiting_ci","ci_failed"):
        status,url=publisher.observe_ci(previous)
        ledger.save(MISSION,{**previous,"state":status,"ci":url})
        return status
    if state in ("passed","quarantined","interrupted"):
        return state
    if state not in (None,"generating","generated"):
        return "quarantined"
    if previous and (previous.get("base")!=base or previous.get("authorization")!=AUTHORIZATION):
        return "head_changed"
    saved={k:dict(v) for k,v in previous.get("roles",{}).items()}
    if set(saved)-set(ROLES) or any(type(v.get("attempts")) is not int or not 1<=v["attempts"]<=2 for v in saved.values()):
        return "quarantined"
    if sum(v["attempts"] for v in saved.values())>5 or sum(v["attempts"]==2 for v in saved.values())>1:
        return "quarantined"
    record={**previous,"owner":owner,"base":base,"authorization":AUTHORIZATION,
            "mode":"four_role_product","state":"generating","roles":saved}
    def persist(state):
        record["state"]=state
        ledger.save(MISSION,{**record,"roles":{k:dict(v) for k,v in saved.items()}})
    if state=="generating" and previous.get("owner")!=owner:
        if not ledger.previous_finished(*previous["owner"]):
            return "busy"
        if any(v.get("status")=="running" for v in saved.values()):
            persist("interrupted")
            return "interrupted"
    if state=="generated":
        if any(saved.get(role,{}).get("status")!="passed" for role in ROLES):
            return "quarantined"
    else:
        for role in ROLES:
            receipt=saved.get(role,{})
            if receipt.get("status")=="passed":
                continue
            if receipt.get("status") not in (None,"invalid"):
                persist("interrupted")
                return "interrupted"
            attempts=receipt.get("attempts",0)
            while attempts<2:
                if attempts and any(v.get("attempts",0)>1 for k,v in saved.items() if k!=role):
                    persist("quarantined")
                    return "quarantined"
                attempts+=1
                saved[role]={"status":"running","attempts":attempts,"owner":owner}
                persist("generating")
                try:
                    raw=provider(prompt(role,attempts>1),ledger=None,
                                 call_id=f"ROADMAP-RETURNING-DELTA-{role.upper()}-{attempts}",
                                 maximum_cents=1,policy=POLICY)
                except Exception:
                    saved[role]["status"]="uncertain"
                    persist("interrupted")
                    return "interrupted"
                if role in ("architect","reviewer") and isinstance(raw,str) and raw.strip()=='"reject"':
                    saved[role]["status"]="rejected"
                    persist("quarantined")
                    return "quarantined"
                if valid(role,raw):
                    saved[role]["status"]="passed"
                    persist("generating")
                    break
                saved[role]["status"]="invalid"
                persist("generating")
                # One correction for a completed invalid output; cap total correction calls to one.
                if attempts>=2 or any(v.get("attempts",0)>1 for k,v in saved.items() if k!=role):
                    persist("quarantined")
                    return "quarantined"
            if saved[role]["status"]!="passed":
                persist("quarantined")
                return "quarantined"
        changes={SOURCE:SOURCE_CODE,TEST:TRUSTED_TEST}
        try:
            ok,_=validate(core,changes,set(changes),image)
        except Exception:
            persist("interrupted")
            return "interrupted"
        if not ok:
            persist("quarantined")
            return "quarantined"
        persist("generated")
    changes={SOURCE:SOURCE_CODE,TEST:TRUSTED_TEST}
    publisher.prepare_manifest(MISSION,base,changes,set(changes))
    proposal=publisher.publish_manifest(MISSION,base,changes,set(changes))
    if proposal is None:
        return "awaiting_core_branch"
    record.update(proposal)
    persist("awaiting_ci")
    return "awaiting_ci"

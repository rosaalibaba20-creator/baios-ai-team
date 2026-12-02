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
from collections import namedtuple

Contract = namedtuple("Contract","id call_tag source test spec source_code trusted_test harness decision categories developer")
FIRST = Contract(MISSION,"RETURNING-DELTA",SOURCE,TEST,SPEC,SOURCE_CODE,TRUSTED_TEST,HARNESS,
    "signed_integer_delta",("negative_delta","zero_delta","positive_delta","reject_bool","reject_negative","reject_noninteger"),
    "Use exactly function returning_delta(current, previous), first if type(current) is not int or type(previous) is not int, then if current < 0 or previous < 0, each raise ValueError('Invalid counts'), then return current - previous.")
SECOND = Contract("club-returning-rate-v1","RETURNING-RATE",
    "src/domains/customer_club/returning_rate.py","tests/tests/test_baios_engineering_returning_rate.py",
    "Implement returning_rate_bps(current, previous), exact nonnegative integers only (bool rejected). Return None for zero previous count, otherwise floor((current-previous)*10000/previous) using integer arithmetic. Raise ValueError('Invalid counts') for invalid input. No I/O.",
    """def returning_rate_bps(current, previous):
    if type(current) is not int or type(previous) is not int:
        raise ValueError('Invalid counts')
    if current < 0 or previous < 0:
        raise ValueError('Invalid counts')
    if previous == 0:
        return None
    return (current - previous) * 10000 // previous
""",
    """import unittest
from domains.customer_club.returning_rate import returning_rate_bps
class ReturningRateTests(unittest.TestCase):
    def test_valid(self):
        for a,b,expected in [(0,0,None),(5,0,None),(0,5,-10000),(5,5,0),(8,5,6000),(2,3,-3334),(4,3,3333)]:
            self.assertEqual(returning_rate_bps(a,b),expected)
    def test_invalid(self):
        for a,b in [(-1,0),(0,-1),(True,0),(0,False),(1.2,0),(0,'3'),(None,0)]:
            with self.assertRaises(ValueError):
                returning_rate_bps(a,b)
""",
    """from domains.customer_club.returning_rate import returning_rate_bps
for a,b,expected in [(0,0,None),(100,0,None),(0,100,-10000),(12,10,2000),(1,3,-6667),(10**40,10**40,0)]:
    assert returning_rate_bps(a,b)==expected
for a,b in [(True,1),(1,False),(-5,0),(0,-5),(1.0,2),(0,[])]:
    try:
        returning_rate_bps(a,b)
    except ValueError:
        continue
    raise AssertionError('Invalid counts accepted')
print('BAIOS_ACCEPTANCE_COMPLETED')
""",
    "signed_floor_basis_points",("zero_baseline","decline","growth","floor_rounding","reject_bool","reject_negative","reject_noninteger"),
    "Use exactly function returning_rate_bps(current, previous), first if type(current) is not int or type(previous) is not int, then if current < 0 or previous < 0, each raise ValueError('Invalid counts'), then if previous == 0 return None, then return (current - previous) * 10000 // previous.")
QUEUE = (FIRST,SECOND)

def approved_source(raw, contract=FIRST):
    if not isinstance(raw,str) or len(raw)>2000:
        return False
    try:
        return ast.dump(ast.parse(raw),include_attributes=False)==ast.dump(ast.parse(contract.source_code),include_attributes=False)
    except (SyntaxError,ValueError,RecursionError):
        return False

def prompt(role, correction=False, contract=FIRST):
    base = "Synthetic public product specification only. No real customer data, credentials, tools or external actions. "+contract.spec+"\n"
    instructions = {
        "architect": "Return JSON string "+json.dumps(contract.decision)+" if the requested decision correctly implements the specification; otherwise \"reject\".",
        "developer": "Architect selected "+contract.decision+". Return only JSON string containing Python source. "+contract.developer+" No docstring, comments or annotations.",
        "tester": "Developer source: "+contract.source_code+"\nReturn JSON array exactly "+json.dumps(list(contract.categories))+" if these acceptance categories are necessary.",
        "reviewer": "Reviewed candidate source: "+contract.source_code+"\nTester requested "+json.dumps(list(contract.categories))+". Return JSON string \"approve\" only if implementation satisfies the spec and has no external effects, otherwise \"reject\"."
    }
    return base+instructions[role]+("\nPrevious completed response failed contract validation; correct format once." if correction else "")

def valid(role, raw, contract=FIRST):
    if not isinstance(raw,str) or len(raw)>4000:
        return False
    try:
        value=json.loads(raw)
    except (ValueError,TypeError,RecursionError):
        return False
    if role=="developer":
        return approved_source(value,contract)
    if role=="architect":
        return value==contract.decision
    if role=="tester":
        return value==list(contract.categories)
    return value=="approve"

def advance_product(ledger, publisher, owner, core, base, image,
                    provider=execute_synthetic, validate=validate_isolated, contract=FIRST):
    if contract not in QUEUE:
        return "quarantined"
    mission=contract.id
    if contract==SECOND and ledger.records.get(FIRST.id,{}).get("state")!="passed":
        return "waiting_for_predecessor"
    if base!=CORE_BASE:
        return "head_changed"
    if ledger.records.get(PREDECESSOR,{}).get("state")!="offline_passed":
        return "waiting_for_predecessor"
    previous=ledger.records.get(mission,{})
    state=previous.get("state")
    if previous and (previous.get("base")!=base or previous.get("authorization")!=AUTHORIZATION):
        return "head_changed"
    if state in ("awaiting_ci","ci_failed"):
        status,url=publisher.observe_ci(previous)
        ledger.save(mission,{**previous,"state":status,"ci":url})
        return status
    if state in ("passed","quarantined","interrupted"):
        return state
    if state not in (None,"generating","generated"):
        return "quarantined"
    saved={k:dict(v) for k,v in previous.get("roles",{}).items()}
    if set(saved)-set(ROLES) or any(type(v.get("attempts")) is not int or not 1<=v["attempts"]<=2 for v in saved.values()):
        return "quarantined"
    if sum(v["attempts"] for v in saved.values())>5 or sum(v["attempts"]==2 for v in saved.values())>1:
        return "quarantined"
    record={**previous,"owner":owner,"base":base,"authorization":AUTHORIZATION,
            "mode":"four_role_product","state":"generating","roles":saved}
    def persist(state):
        record["state"]=state
        ledger.save(mission,{**record,"roles":{k:dict(v) for k,v in saved.items()}})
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
        if any(saved.get(role, {}).get("status") != "passed" for role in ROLES):
            try:
                publisher.preflight_write(base)
            except Exception:
                # No model call, no new receipt; retry only the non-paid capability check.
                return "publication_preflight_blocked"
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
                    raw=provider(prompt(role,attempts>1,contract),ledger=None,
                                 call_id=f"ROADMAP-{contract.call_tag}-{role.upper()}-{attempts}",
                                 maximum_cents=1,policy=POLICY)
                except Exception:
                    saved[role]["status"]="uncertain"
                    persist("interrupted")
                    return "interrupted"
                if role in ("architect","reviewer") and isinstance(raw,str) and raw.strip()=='"reject"':
                    saved[role]["status"]="rejected"
                    persist("quarantined")
                    return "quarantined"
                if valid(role,raw,contract):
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
        changes={contract.source:contract.source_code,contract.test:contract.trusted_test}
        try:
            ok,_=validate(core,changes,set(changes),image)
        except Exception:
            persist("interrupted")
            return "interrupted"
        if not ok:
            persist("quarantined")
            return "quarantined"
        persist("generated")
    changes={contract.source:contract.source_code,contract.test:contract.trusted_test}
    try:
        publisher.prepare_manifest(mission,base,changes,set(changes))
        proposal=publisher.publish_manifest(mission,base,changes,set(changes))
    except Exception:
        # Keep the generated checkpoint, never repay for completed role work.
        return "publication_blocked"
    if proposal is None:
        return "awaiting_core_branch"
    record.update(proposal)
    persist("awaiting_ci")
    return "awaiting_ci"


def advance_queue(ledger,publisher,owner,core,base,image,provider=execute_synthetic,validate=validate_isolated):
    """Advance only one scoped mission per cycle, never skip a blocked predecessor."""
    for contract in QUEUE:
        receipt=ledger.records.get(contract.id,{})
        if receipt and (receipt.get("base")!=base or receipt.get("authorization")!=AUTHORIZATION):
            return contract.id,"head_changed"
        if receipt.get("state")!="passed":
            return contract.id,advance_product(ledger,publisher,owner,core,base,image,provider,validate,contract)
    return "four-role-product-queue","passed"

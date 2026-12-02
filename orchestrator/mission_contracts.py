"""Fail-closed registry of reviewed source-mission contracts.

A registry entry is not authorization for a provider invocation. Only the
existing report-summary mission is registered; new entries require reviewed
publication policy, acceptance harness and ledger policy.
"""
from dataclasses import dataclass
from types import MappingProxyType
from publication_review import SOURCE, TEST, reviewed_manifest


@dataclass(frozen=True)
class MissionContract:
    mission_id: str
    allowed_paths: frozenset
    review: object


CONTRACTS = MappingProxyType({
    "club-report-summary": MissionContract(
        "club-report-summary", frozenset({SOURCE, TEST}), reviewed_manifest
    ),
})


def resolve_contract(task):
    contract = CONTRACTS.get(task.get("id"))
    if contract is None:
        raise ValueError("Unregistered engineering mission")
    if task.get("gate") != "engineering" or task.get("execution") != "enabled":
        raise ValueError("Engineering mission not enabled")
    paths = task.get("allowed_paths")
    if not isinstance(paths, list) or any(type(path) is not str for path in paths):
        raise ValueError("Invalid mission paths")
    if len(paths) != len(contract.allowed_paths) or frozenset(paths) != contract.allowed_paths:
        raise ValueError("Mission paths do not match reviewed contract")
    return contract

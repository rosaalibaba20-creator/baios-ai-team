"""Bounded mission execution; adapters own validation and publication."""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Outcome:
    status: str
    attempts: int
    detail: str

def execute_mission(generate: Callable, validate: Callable, publish: Callable,
                    record: Callable, max_attempts: int = 3) -> Outcome:
    if not 1 <= max_attempts <= 3:
        raise ValueError("Invalid repair limit")
    feedback = ""
    for attempt in range(1, max_attempts + 1):
        candidate = generate(feedback)
        passed, diagnostic = validate(candidate)
        if passed:
            reference = publish(candidate)
            outcome = Outcome("published", attempt, str(reference))
            record(outcome)
            return outcome
        # Diagnostics remain local; generator must sanitize before external use.
        feedback = str(diagnostic)
    outcome = Outcome("blocked", max_attempts, "Validation failed")
    record(outcome)
    return outcome

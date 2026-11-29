"""Bounded roadmap execution adapter; no arbitrary model-generated commands."""
from autonomous_engine import execute_mission

def execute_roadmap(mission, handlers, checkpoint, record):
    key = mission["id"]
    if (mission["gate"] != "engineering" or mission["execution"] != "enabled"
            or mission["status"] != "planned" or key not in handlers):
        raise ValueError("Roadmap mission not authorized")
    generate, validate = handlers[key]
    return execute_mission(generate, validate,
                           lambda candidate: checkpoint(key, candidate),
                           record, max_attempts=2)

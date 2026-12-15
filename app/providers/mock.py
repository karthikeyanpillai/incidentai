import json
from pathlib import Path

from app.schemas import Analysis, Patch, Regression


class MockProvider:
    """Scenario fixtures. No model call and no verification shortcuts."""

    def generate(self, schema, context):
        data = context["incident"]
        case = json.loads(Path("demo/cases.json").read_text())[data["title"]]
        fixture = json.loads(Path("demo/sample_incidents", case["fn"] + ".json").read_text())
        if any(data.get(k) != v for k, v in fixture.items()) or data.get("logs"):
            raise ValueError("Select an unchanged mock example")
        if schema is Analysis:
            return Analysis(
                facts=[data["stack_trace"], case["old"]],
                hypothesis=case["why"],
                assumptions=[data["description"]],
                heuristic_confidence=0.9,
                file="service.py",
                function=case["fn"],
                plan=data["description"],
            )
        if schema is Regression:
            return Regression(code=case["code"])
        return Patch(old=case["old"], new=case["new"], explanation=data["description"])

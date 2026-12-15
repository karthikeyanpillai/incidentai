from app.schemas import Analysis


def analyze(provider, context):
    result = provider.generate(Analysis, context)
    if (
        result.function not in context["symbols"].get(result.file, [])
        or not result.facts
        or not 0 <= result.heuristic_confidence <= 1
    ):
        raise ValueError("Unsupported hypothesis")
    return result

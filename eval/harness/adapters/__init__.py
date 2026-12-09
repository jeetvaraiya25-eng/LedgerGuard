"""Reference adapters. None of them receive ground-truth labels."""

from eval.harness.adapters.abstain import AbstainAdapter
from eval.harness.adapters.deterministic import DeterministicAdapter
from eval.harness.adapters.exact import ExactMatchAdapter

ADAPTERS = {
    "abstain": AbstainAdapter,
    "deterministic": DeterministicAdapter,
    "exact": ExactMatchAdapter,
}


def build_adapter(name: str):
    if name not in ADAPTERS:
        raise KeyError(name)
    return ADAPTERS[name]()

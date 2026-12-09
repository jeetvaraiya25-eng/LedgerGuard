"""Reference adapters. None of them receive ground-truth labels."""

from eval.harness.adapters.abstain import AbstainAdapter
from eval.harness.adapters.deterministic import DeterministicAdapter
from eval.harness.adapters.exact import ExactMatchAdapter
from eval.harness.adapters.investigating import MultiAgentAdapter, SingleAgentAdapter

ADAPTERS = {
    "abstain": AbstainAdapter,
    "deterministic": DeterministicAdapter,
    "exact": ExactMatchAdapter,
    "multi_agent": MultiAgentAdapter,
    "single_agent": SingleAgentAdapter,
}


def build_adapter(name: str):
    if name not in ADAPTERS:
        raise KeyError(name)
    return ADAPTERS[name]()

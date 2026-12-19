"""Tiny deterministic model nodes and a safe, explicit activation chain.

Nodes are deliberately ordinary Python functions, not executable model output.
"""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Activation:
    model: str
    output: str
    fired: bool

@dataclass(frozen=True)
class ModelNode:
    name: str
    run: Callable[[str], str | None]

class ModelChain:
    def __init__(self, nodes=None):
        self.nodes = nodes or [
            ModelNode("has_question", lambda x: "question" if "?" in x else None),
            ModelNode("has_greeting", lambda x: "greeting" if any(w in x.lower().split() for w in ("hi", "hello", "hey")) else None),
            ModelNode("contains_number", lambda x: "number" if any(c.isdigit() for c in x) else None),
            ModelNode("long_input", lambda x: "long" if len(x.split()) >= 5 else None),
            ModelNode("short_input", lambda x: "short" if len(x.split()) <= 2 else None),
        ]
    def run(self, text):
        value = text
        activations = []
        for node in self.nodes:
            result = node.run(value)
            fired = result is not None
            activations.append(Activation(node.name, str(result or ""), fired))
            # A fired node's output is the next node's input, otherwise pass through.
            if fired: value = str(result)
        return value, [a.__dict__ for a in activations]

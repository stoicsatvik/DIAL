"""Pure action decisions. No tool execution or model calls."""
from dataclasses import dataclass
from enum import Enum
import json

class Decision(str, Enum):
    EXECUTE = "execute"
    REUSE = "reuse"
    BLOCK = "block"
    UNKNOWN = "unknown"

@dataclass(frozen=True)
class Contract:
    required: tuple[str, ...]
    read_only: bool = False
    prerequisites: tuple[str, ...] = ()

@dataclass(frozen=True)
class State:
    principal: str
    snapshot: str | None
    permissions: frozenset[str]
    facts: frozenset[str]

class Evaluator:
    def __init__(self, contracts):
        self.contracts = dict(contracts)
        self.cache = {}

    def key(self, name, args, state):
        return (state.principal, state.snapshot, name,
                json.dumps(args, sort_keys=True, allow_nan=False))

    def evaluate(self, name, args, state):
        c = self.contracts.get(name)
        if c is None:
            return Decision.UNKNOWN, "unknown contract"
        if not isinstance(args, dict) or any(
            k not in args or args[k] is None for k in c.required
        ):
            return Decision.BLOCK, "invalid arguments"
        if name not in state.permissions:
            return Decision.BLOCK, "permission absent"
        if not set(c.prerequisites) <= state.facts:
            return Decision.UNKNOWN, "prerequisite unverified"
        try:
            key = self.key(name, args, state)
        except (TypeError, ValueError):
            return Decision.BLOCK, "non-JSON arguments"
        if c.read_only and state.snapshot is not None and key in self.cache:
            return Decision.REUSE, "verified snapshot result"
        return Decision.EXECUTE, "declared contract satisfied"

    def observe(self, name, args, state, result, success):
        c = self.contracts.get(name)
        if not c or not c.read_only or not success:
            self.cache.clear()
            return
        if state.snapshot is not None and self.evaluate(name, args, state)[0] == Decision.EXECUTE:
            self.cache[self.key(name, args, state)] = json.dumps(result, allow_nan=False)

    def result(self, name, args, state):
        if self.evaluate(name, args, state)[0] != Decision.REUSE:
            raise ValueError("reuse not verified")
        return json.loads(self.cache[self.key(name, args, state)])

"""
Memoisation of Spectra's realisability and counter-strategy answers.

A search reaches the same specification by more than one path: two branches
degrade different guarantees in the same way, or a degradation is undone by a
later one. This answers repeats from memory instead of running a full synthesis
again.

**Exact text, deliberately.** The key is the file Spectra would be given, after
`pRespondsToS_substitution`, together with the CLI options that are not the file
name. Semantic equivalence is not enough: Spectra's realisability is not a purely
semantic function of the specification (see `five_step`), and a counter-strategy
names the formulas of the text it was computed for.

**One answer serves two questions.** A `--counter-strategy` run also prints the
realisability verdict, so a later realisability-only query is answered from it.
The converse does not hold, so a realisability-only entry never answers a
counter-strategy query.

Sound because the answer is a function of the key. Spectra's BDD engine may reach
a different counter-strategy on a second run of the same text, but either one is
a valid counter-strategy for that text.

`SPEC_REPAIR_SPECTRA_CACHE=0` turns it off, for the ablation that measures it.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

COUNTER_STRATEGY = "counter_strategy"
REALISABILITY = "realisability"

_ENV = "SPEC_REPAIR_SPECTRA_CACHE"


@dataclass
class SpectraResultCache:
    enabled: bool = True
    _entries: Dict[str, str] = field(default_factory=dict, repr=False)
    calls: int = 0
    hits: int = 0

    @staticmethod
    def key_for(kind: str, spectra_text: str, options: tuple) -> str:
        digest = hashlib.sha256(spectra_text.encode("utf-8")).hexdigest()
        return f"{kind}:{' '.join(options)}:{digest}"

    def lookup(self, kind: str, spectra_text: str, options: tuple) -> Optional[str]:
        """The cached CLI output for this question, or None."""
        if not self.enabled:
            return None
        self.calls += 1
        kinds = (COUNTER_STRATEGY, REALISABILITY) if kind == REALISABILITY else (COUNTER_STRATEGY,)
        for k in kinds:
            output = self._entries.get(self.key_for(k, spectra_text, options))
            if output is not None:
                self.hits += 1
                return output
        return None

    def put(self, kind: str, spectra_text: str, options: tuple, output: Optional[str]) -> None:
        # Only a verdict is worth keeping: anything else is an error the caller
        # should see again, not a cached one.
        if self.enabled and output is not None and "Result: Specification is" in output:
            self._entries[self.key_for(kind, spectra_text, options)] = output

    def lookup_or_compute(self, kind: str, spectra_text: str, options: tuple,
                          compute: Callable[[], Optional[str]]) -> tuple:
        """(output, cached): the answer, and whether it came from memory."""
        output = self.lookup(kind, spectra_text, options)
        if output is not None:
            return output, True
        output = compute()
        self.put(kind, spectra_text, options, output)
        return output, False

    def reset(self) -> None:
        self._entries.clear()
        self.calls = 0
        self.hits = 0

    def __len__(self) -> int:
        return len(self._entries)


def from_environment() -> SpectraResultCache:
    return SpectraResultCache(enabled=os.environ.get(_ENV, "1").strip() != "0")

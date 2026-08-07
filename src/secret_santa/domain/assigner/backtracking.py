"""Randomized backtracking implementation of the Assigner port.

- **Bipartite matching (Hopcroft-Karp)**: provably efficient but several times
  the code to review, and sampling a *random* matching needs extra machinery
  anyway. For family-scale inputs, backtracking resolves in microseconds.

How it works:

1. Build each giver's candidate set (everyone except themselves and their
   forbidden receivers).
2. Order givers most-constrained-first (fewest candidates — "MRV"): dead ends
   then surface at shallow depth, which prunes the search dramatically.
3. Shuffle each candidate list with the injected ``rng`` — randomness lives
   only in these tie-breaks, so a seeded rng reproduces the draw exactly.
4. Depth-first assign, tracking receivers already taken; backtrack on dead
   ends.

The result samples *a* valid assignment with every valid assignment reachable,
though not perfectly uniformly across all of them — an accepted, documented
trade-off for this scale.

Worst-case runtime is exponential in theory, but hitting it requires
adversarial constraint patterns that also make the instance nearly infeasible;
grouped-family constraints are nowhere near it.

A diagrammed walkthrough of the algorithm lives in ``BACKTRACKING.md`` next to
this module.
"""

import logging
import random
from collections.abc import Iterator, Mapping, Sequence, Set

from secret_santa.domain.assigner.errors import DuplicateMembers, InfeasibleAssignment
from secret_santa.domain.models import PersonId

logger = logging.getLogger(__name__)


class BacktrackingAssigner:
    """Implements ``secret_santa.domain.assigner.interface.Assigner``."""

    def assign(
        self,
        member_ids: Sequence[PersonId],
        # TODO: (post take home, brice) perhaps we should add the provenance of the forbidden entry
        # in order to know which constraint could not be satisfied
        forbidden: Mapping[PersonId, Set[PersonId]],
        rng: random.Random,
    ) -> dict[PersonId, PersonId]:
        members = list(member_ids)
        # Should never happen in practice
        if len(set(members)) != len(members):
            raise DuplicateMembers("member_ids contains the same person more than once")
        if len(members) < 2:
            raise InfeasibleAssignment("a draw needs at least 2 members")

        candidates = {
            giver: set(members) - set(forbidden.get(giver, ())) - {giver} for giver in members  # self-ban always applies
        }
        # Cheap pre-check: a giver with zero candidates makes the whole draw
        # impossible, and checking up front gives a message naming every such
        # giver (there may be several — history plus exclusions can strand
        # more than one person at once).
        blocked = sorted(str(giver) for giver, receivers in candidates.items() if not receivers)
        if blocked:
            raise InfeasibleAssignment(f"no allowed recipient for: {', '.join(blocked)} — every candidate is excluded")

        # MRV order, with str(id) as a deterministic tie-break; candidate
        # lists are sorted before shuffling so a seeded rng is reproducible
        # regardless of set iteration order.
        order = sorted(members, key=lambda giver: (len(candidates[giver]), str(giver)))
        shuffled: dict[PersonId, list[PersonId]] = {}
        for giver in order:
            receivers = sorted(candidates[giver], key=str)
            rng.shuffle(receivers)
            shuffled[giver] = receivers

        logger.debug("searching draw for %d members (%d givers with explicit constraints)", len(members), len(forbidden))
        result: dict[PersonId, PersonId] = {}
        taken: set[PersonId] = set()
        backtracks = 0

        # Depth-first search with an explicit stack instead of recursion, so
        # the search depth (= member count) can never hit Python's recursion
        # limit. ``stack[d]`` iterates the receivers giver ``order[d]`` has
        # not tried yet; the giver at the top of the stack is always the one
        # currently looking for a receiver.
        stack: list[Iterator[PersonId]] = [iter(shuffled[order[0]])]
        while stack:
            giver = order[len(stack) - 1]
            receiver = next((r for r in stack[-1] if r not in taken), None)
            if receiver is None:
                # This giver has exhausted every receiver: backtrack — drop the
                # frame and free the previous giver's receiver so that giver
                # can try its next candidate.
                stack.pop()
                if stack:
                    backtracks += 1
                    taken.remove(result.pop(order[len(stack) - 1]))
                continue
            result[giver] = receiver
            taken.add(receiver)
            if len(stack) == len(order):  # every giver has a receiver
                logger.debug("draw found after %d backtracks", backtracks)
                return result
            stack.append(iter(shuffled[order[len(stack)]]))

        logger.debug("search exhausted after %d backtracks: no valid draw", backtracks)
        raise InfeasibleAssignment("the constraints cannot all be satisfied together")

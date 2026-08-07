
# How the backtracking assigner works
### In practice this would be documented in notion or confluence

`BacktrackingAssigner.assign` receives the list of members and a
`forbidden: giver -> {receivers}` map, and must return a **permutation**:
every member gives exactly once and receives exactly once, never to
themselves, never to a forbidden receiver. It does not know *why* a pair is
forbidden — the service builds that map from the business rules (recent
history, immediate family), so the algorithm never changes as rules are added.

## The pipeline

```mermaid
flowchart TD
    A["member_ids + forbidden map"] --> B["1. Build candidate sets<br/>candidates[g] = members − forbidden[g] − {g}"]
    B --> C{"Any giver with<br/>zero candidates?"}
    C -- yes --> X["InfeasibleAssignment<br/>(names every blocked giver)"]
    C -- no --> D["2. Order givers by fewest<br/>candidates first (MRV)"]
    D --> E["3. Shuffle each candidate list<br/>with the injected rng"]
    E --> F["4. Depth-first search<br/>(explicit stack, backtracking)"]
    F -- "all givers placed" --> G["giver → receiver permutation"]
    F -- "search exhausted" --> Y["InfeasibleAssignment"]
```

Step 2 (**MRV** — minimum remaining values) is what keeps the search fast:
the most constrained giver is placed first, so contradictions surface at
shallow depth instead of after a long chain of assignments has to be undone.
Step 3 is the only place randomness enters — the search itself is
deterministic, so a seeded `rng` reproduces a draw exactly.

## The search, on an example

Four members. Alice and Bob are a couple (mutually forbidden), and Carol drew
Dan last year:

```text
candidates[Alice] = {Carol, Dan}       candidates[Carol] = {Alice, Bob}
candidates[Bob]   = {Carol, Dan}       candidates[Dan]   = {Alice, Bob, Carol}
```

MRV order: `Alice, Bob, Carol, Dan` (Dan, least constrained, goes last).
Suppose the shuffle produced the candidate orders shown left to right:

```mermaid
flowchart TD
    R["Alice gives to…"] --> A1["Dan ✓<br/>taken = {Dan}"]
    A1 --> B1["Bob gives to…<br/>Dan is taken → Carol ✓<br/>taken = {Dan, Carol}"]
    B1 --> C1["Carol gives to…<br/>Alice ✓<br/>taken = {Dan, Carol, Alice}"]
    C1 --> D1["Dan gives to…<br/>Alice, Carol taken → Bob ✓"]
    D1 --> OK(["Solution:<br/>Alice→Dan, Bob→Carol,<br/>Carol→Alice, Dan→Bob"])

    style OK fill:#dfd,stroke:#3a3
```

A dead end looks like this: had Carol's list started with `Bob`, taking it
would leave Dan with every remaining receiver already taken — Dan's frame
exhausts, the stack pops back to Carol, Carol's receiver is freed, and Carol
tries her next candidate. That undo-and-retry is one **backtrack** (the
implementation counts them for its debug logs):

```mermaid
flowchart TD
    C1["Carol gives to… Bob ✓<br/>taken = {Dan, Carol, Bob}"] --> D1["Dan gives to…<br/>Alice? forbidden route exhausted<br/>every candidate taken ✗"]
    D1 -. "backtrack: pop Dan's frame,<br/>free Bob" .-> C2["Carol tries next: Alice ✓"]
    C2 --> D2["Dan gives to… Bob ✓"]
    D2 --> OK(["Solution found"])

    style D1 fill:#fdd,stroke:#a33
    style OK fill:#dfd,stroke:#3a3
```

The search is **complete**: it either finds a valid permutation (any valid
one is reachable, though not sampled perfectly uniformly) or proves none
exists and raises `InfeasibleAssignment`. That is the reason for preferring
it over shuffle-and-retry, which cannot tell "unlucky" from "impossible" —
with tight constraints (two 3-person families among 6 people) most random
derangements are invalid and a retry loop becomes flaky.

## Implementation notes

- The DFS uses an explicit stack of candidate iterators rather than
  recursion: `stack[d]` iterates the receivers giver `order[d]` has not tried
  yet, so the depth (= member count) can never hit Python's recursion limit.
- Candidate lists are sorted before shuffling so the draw depends only on the
  rng seed, not on set iteration order.
- Worst-case runtime is exponential in theory, but hitting it requires
  adversarial constraint patterns that also make the instance nearly
  infeasible; family-scale inputs resolve in microseconds.

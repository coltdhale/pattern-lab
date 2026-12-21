# Scaling assessment

KEV can generate small conditional outputs and reuse learned relationships. Its current learning rule has a barrier that additional repetitions of the same data do not resolve.

Each input has two, three or four binary features, presented as opaque symbol IDs. The outcome is the parity of all the bits. Every assignment is shown 600 times in shuffled balanced order. Evaluation uses all assignments with updates disabled. Five seeds are run per width. A full-context table and pair-count control receive identical training events. The hierarchy has 512 record slots and a proposal budget of 128.

| Input bits | KEV hierarchy | Pair-count control | Full-context table |
| --- | ---: | ---: | ---: |
| 2 | 100% | 100% | 100% |
| 3 | 50% | 50% | 100% |
| 4 | 50% | 50% | 100% |

The hierarchy retained four active definitions in each two-bit run and zero in all three- and four-bit runs. Each smaller conjunction in balanced parity is individually uninformative about the output. The existing rule rewards intermediate candidates for improving outcome prediction, so it has no supervised reason to promote a first pair on this input. A table memorizes all cases, requiring 2^n entries for n bits. These in-sample results reveal the mechanism's response to the test. They do not measure generalization to unseen assignments.

Run `python -m examples.scaling_probe` in a no-network container with source mounted read-only. The [per-seed data](../experiments/scaling/parity.json) record model counts and elapsed time. Further tests should explore separately rewarded intermediate tasks, learned representations, variable-length text, retention and compute costs at multiple scales.

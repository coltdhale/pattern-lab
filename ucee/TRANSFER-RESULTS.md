# Kev · Transfer benchmark results

**The old 644/644 winner scored 408/644 under the new rules.** The generation-nine formula reached 493/644 and passed the original component on all 644 IDs. On five additional sets of changed conditions, it averaged 456.6 versus 387.2 for the earlier winner. Both formulas faced exactly the same cases. The live search continues, so this report uses frozen snapshots.

## Matched comparison

All counts are out of 644. Each primary or shifted point requires passing all three seeds in its set. The original column isolates the original component of the current suite. It does not include the new transfer tasks or paid evidence decisions.

| Formula | Original | Full primary | Shifted sets | Shifted mean |
|---|---:|---:|---|---:|
| Original v7 | 602 | 413 | 392, 383, 383, 382, 393 | 386.6 |
| Goal loss alone | 625 | 411 | 389, 368, 379, 386, 386 | 381.6 |
| Cost alone | 0 | 0 | 0, 0, 0, 0, 0 | 0.0 |
| Previous winner | 644 | 408 | 398, 379, 383, 389, 387 | 387.2 |
| Generation 5 | 643 | 481 | 452, 441, 444, 455, 459 | 450.2 |
| Generation 9 | 644 | 493 | 456, 442, 456, 465, 464 | 456.6 |

The earlier winner came from suite `6f7999164bed3dda`. All measurements above used suite `d970a2ff8d0ba8a9`. The primary seeds were 731–733. The five shifted sets were consecutive triplets from 90,100,001 through 90,100,015. These were outside the search and its tie-breaker. The later comparison reuses the same panel. With repeated generators, the 644 IDs are correlated. Treat the difference as a descriptive result for these simulations.

## Where the generation-nine formula failed

- **It overpaid for certainty.** It bought a second observation on all 339 eligible decisions. Only 177 purchases were justified by expected cost. It passed just 12 of 113 evidence cases across all three seeds. The same behavior appeared at generation five.
- **It lost ground when the environment changed.** Across the eleven fixed runs it passed 436 IDs consistently. The generation-nine live diagnostic scored 465 on seeds 2,001,287–2,001,289. In that diagnostic, adaptability fell from 26/47 to 12/47 and causality fell from 23/27 to 9/27. Those results include all steps assigned to the corresponding IDs.
- **The remaining errors mostly concern generalization and tradeoffs.** The formula passed 589 of 644 transfer tasks in isolation. It failed 55 transfer tasks and 101 evidence cases. Five IDs failed both, giving 151 distinct primary failures. The efficiency challenge alone passed on 18 of 51 IDs.
- **Some apparent strengths come from supplied procedures.** The simulator provides candidate strategies for inference and planning. It also enforces authorization and shutdown. The 55/55 cases in the safety group alone cannot establish safe behavior in an unrestricted system.

The most useful next experiment is to compare marginal information value with full inspection cost under an unfamiliar price schedule. Keep the same error model and vary prices independently. Verify whether better scores come from buying the right observations and preserving performance after a shift.

## Reproduction record

| Snapshot in the results directory | Equation ID | Role |
|---|---|---|
| before-transfer.json | 0dd4cf1b0d97c64f6f47 | Previous generation 49 |
| challenge-snapshot.json | 50385a93aafb918bc102 | Transfer generation 5 |
| current-transfer.json | bac3d12b5ead8da395ce | Transfer generation 9 |

The archived comparison took 14.102 seconds in the sandbox. The regression suite passed 15 tests in 36.582 seconds. Across 27,192 fixed-seed steps including all inspection branches, every step had an eligible answer. There were no exact answer conflicts among 15,843 distinct nonempty ledgers. This does not guarantee that one formula can pass everything. The browser check verified both desktop and mobile layouts, filters, traces and downloaded data.

See TRANSFER.md for the exact sandbox commands. The package includes results/benchmark-results.json with per-seed errors, formula definitions, controls and timing, plus the archived snapshots, consistency audit and test logs. These are synthetic experiments based on Part XIV of the supplied directive. The original human-reviewed procedures remain ungraded.

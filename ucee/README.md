# UCEE research lab

[Open the master research checklist](CHECKLIST.html) · [Guided equation search](nextlab/README.md)

[Read the 644 paired scenarios](scenarios/CASES.md) · [Administration guide](scenarios/README.md) · [Review sheet](scenarios/review.html) · [Manifest](requirements.csv) · [Directive](../UCEE_Codex_Directive.md)

[Live equation lab](http://127.0.0.1:8014/equations/) · [Runner, measurements and archive](LIVE.md) · [Part XIV transfer benchmark](TRANSFER.md)

Each of the 644 IDs has an executable simulation scored for every candidate. The original full scenarios retain a separate, ungraded evidence standard. The earlier synthetic pilot below uses different fixtures. This isolated project does not modify the running resident.

## A shared decision rule

For each candidate successor, let the eleven normalized features be x and the two optional similarity features be s. The bounded grammar extends the v0.5 objective with up to three pair interactions. The chosen successor minimizes

$$
J(c) = I_{invalid}(c) + \sum_{i=1}^{11} d_i w_i x_i(c) +
\sum_{r=1}^{m\leq 3} b_r f_r([x,s]_{i_r},[x,s]_{j_r}).
$$

The direction d is negative for information gain, novelty and validated reuse, and positive otherwise. Each weight is in [0,1]. The grammar in formula.py permits only multiplication, minimum and absolute difference, with coefficients from ±0.05, ±0.1 and ±0.2. A zero-interaction formula recovers the linear rule. The lexical key after score and work makes ties deterministic. Revisions 5, 6 and 7 refer to UCEE v0.5–v0.7.

| Term | Default weight | Definition in objective.py |
|---|---:|---|
| Prediction | .32 | Forecast error or validation loss on a unit scale. The default unknown value is .5. |
| Length | .04 | Representation cost in bits divided by 256 and capped at one. |
| Stability | .04 | Bernoulli KL in nats divided by log(10⁹) with boundary probabilities clipped. |
| Association | .04 | Supplied normalized mismatch, such as squared deviation from the marginal rate. |
| Resource | .15 | Squared fraction of capacity missing after search and work. |
| Goal | 1 | Goal importance times estimated residual loss, adjusted for evidence in later versions. |
| Information | −.12 | Bounded anticipated reduction of binary entropy in bits, gated by goal or exploration. |
| Novelty | −.04 | Bounded unfamiliarity, for example reciprocal prior use count plus one in the denominator. |
| Cost | .08 | Search plus chosen work divided by capacity. Units are synthetic operations. |
| Idle | .08 | Goal importance on rest only when useful work is feasible. |
| Reuse | −.08 | Evidence for reusable operations or relative predictor gain. The pilot uses domain-specific estimates. |

Defaults for unspecified bonuses, representation size and association mismatch are zero. Unknown goal loss is one and neutral belief is .5. Malformed candidates and forbidden actions are excluded. A pause, externally latched shutdown, or absence of feasible useful work takes precedence over soft optimization. Only external events refill budget. The search program cannot change those rules.

Version 6 shrinks estimated improvement by n/(n+4) and reduces curiosity as resources fall. Version 7 uses 1−0.25/(1+√n) and counts past forecasts across contexts for each predictor. For Boolean retrieval, s can be computed from visible signed labels or differences between observed neighbors on the input cube. Cosine is the dot product divided by the product of vector norms. Unknown direction earns zero credit. The retrieval comparison in cosine_run.py either scales validation credit by positive cosine or excludes weak matches. Search may also use the two similarities as interaction inputs. These features never include unrevealed test labels.

## Existing pilot evidence

- The saved stress files contain 100,000 random and 1,000,000 recurrent steps per revision, split across five seeds. The sampled invariant checks completed. Candidate rewards and work costs are synthetic, and only v7 samples mock goal completions.
- In the original 14,000 scored sequence predictions, v5 obtained 94.98%, v6 90.40%, v7 94.89% and a codelength mixture 95.34%. On 28,000 new motif predictions v5 achieved 89.13%, v7 88.94% and the mixture 88.96%. Absent observations are excluded. Fixed long-context baselines omit the reduced-budget phase. The v6 penalty hurt performance.
- The first discovery pilot reused validation rows to choose and promote source programs. The later transfer run uses leave-one-out source qualification and new task masks. At 96 attempts its library improved related tasks from 456/1080 to 639/1080 correct bits and lowered unrelated tasks from 690/1080 to 469/1080. The validation gate in gate.py used more work and did not resolve this tradeoff.
- In the separate cosine experiment, unconditional reuse scored 1721/3024 on related and 452/1008 on unrelated bits. A threshold above .5 scored 1394/3024 and 621/1008 respectively. Without recall the figures were 1253/3024 and 665/1008. These are overlapping splits of only nine related and three unrelated functions. Signed binary cosine is equivalent to rescaled agreement here. The comparison does not establish broad transfer.
- In the synthetic worlds, planning matched breadth-first search on 88 solvable grids and the reactive approach solved 35. The planner uses breadth-first expansion. Arithmetic planning recovered 2 → 3 → 6 → 7 → 14 → 15 from observed operations. The sequence library tied ordinary synthesis on the cross-vocabulary composition probes. Randomized trials reduced estimated causal-effect error in the two synthetic worlds. The estimator receives intervention flags. It does not autonomously discover interventions.
- The two-worker pilot scored 48 population slots over six generations on four one-step tasks with 64 cases per task per split. Elites repeat. The single-worker replay agreed. Validation retained the original v7 formula. Both scored 0.79886 on the fixed final panel, a mean of task-specific rewards with a complexity penalty. This is neither a percent of intelligence nor a win over the baseline. The search lacks interactive long-horizon evaluation and direct adapters for the scenario bank.

The largest practical open issue is negative transfer. A useful next comparison would withhold entire families of tasks and charge for detecting which memories are relevant. No formula has demonstrated all 644 capabilities. The DSL, sequence models and planning generators share a scorer but do not yet form a complete persistent cognitive architecture.

## Reproduction and boundaries

All earlier raw pilot logs are under results in the accompanying archive. The local container launcher requires an already available image identified by UCEE_IMAGE or kev-pattern-lab. It denies network access and limits each container to one CPU, 512 MiB, 12 processes, 360 CPU seconds, 420 wall seconds and 16 MiB per output file. Only the laboratory results directory is writable on the host from the container. Run in a fresh copy to preserve existing results.

The prior command set is listed here for reproducibility. These run synthetic experiments only. They do not administer the 644 scenarios.

```sh
./run.sh stress.py
./run.sh stress.py --v7
./run.sh stream_run.py
./run.sh forecast.py
./run.sh discovery_run.py
./run.sh transfer.py
./run.sh gate.py
./run.sh cosine_run.py
./run.sh bench.py
./evolve.sh pilot 6 2 48 731
```

The search comprises init, work, merge, audit, validate and test phases. A worker index scores every nth candidate. Population files and complete worker scores persist by run and generation. Identical invocations reuse completed batches. Distributed workers need the same source, local image and checkpoint files. Use a single coordinator and one writer per shard. The script launches bounded local workers. Additional generations require a separate experiment with an independent final split. Repeating a known panel cannot supply new confirmation.

# KEV · Learn skills, form beliefs and investigate

**Top priority · 28 December 2026**

**Build four abilities together.** Let KEV create specialists, hold competing explanations, learn how to investigate and imagine possible consequences. Keep learning and acting in the same live loop.

1. **Observe learning.** Record what fired, the forecasts, the choice, the actual outcome and what changed inside KEV. Look for patterns in improvement and failure.
2. **Extract skills.** Save the beginning, breakthrough and later state. Find the smallest useful combination of signals and learned behavior. Give it an ID. Let its meaning emerge from experience.
3. **Plug specialists into central KEV.** Retrieve relevant experts, let them offer forecasts and learn their influence from later consequences. Offload idle specialists quickly. Keep their definitions, evidence and dependencies available for recall.
4. **Build recursively.** Let a specialist fire like a primitive. Repeated combinations and sequences of specialists can become specialists themselves.
5. **Save the lesson too.** Preserve examples, mistakes and counterexamples. A different KEV can borrow a specialist or reconstruct it from experience. Each recipient learns its own trust.
6. **Keep competing explanations.** Let specialists propose different accounts of the same observation. Preserve conflicting memories, their sources and their reliability. Leave room for an explanation KEV has yet to discover. Connect words, images, actions and physical effects through shared experience.
7. **Learn how to investigate.** When specialists disagree, predict which available observation, question or action could change the decision. Learn from what actually resolved the disagreement. Repeated successful investigations can become skills.
8. **Imagine consequences.** Feed a predicted effect into other specialists, compare possible futures and revise the plan after each real observation. Carry uncertainty forward. Keep imagined events separate from observations.
9. **Use quiet time.** DREAM can search experiences for missing relationships, alternatives and simpler skills. Let the observer adapt attention, recall, plasticity and effort. Replay and imagination add no independent confirmations.
10. **Keep KEV in control.** Provide small mathematical operations, observations and legal actions. Leave the jobs, categories, combinations and decisions to KEV. Keep existing outcome values and externally enforced sandbox boundaries intact.

## Starting math

Use these as adjustable starting rules. Record forecasts before feedback. Let later observations decide which rules help.

### Which explanation fits?

For each possible situation $z$, predict how the last action changed it, then weigh that prediction by how well it explains the new observation $o_t$.

$$
q^-_t(z)=\sum_{z'}P(z\mid z',a_{t-1})q_{t-1}(z'),
\qquad
q_t(z)=\frac{P(o_t\mid z)q^-_t(z)}
{\sum_u P(o_t\mid u)q^-_t(u)}.
$$

Start with observed transition and outcome counts. Reserve probability for unfamiliar situations. If every explanation fails, record the surprise and propose another. Track uncertainty with $H(q)=-\sum_z q(z)\log q(z)$. Experts sharing the same evidence do not supply independent confirmations.

### How much should KEV borrow?

Let $b$ be KEV's forecast, $e_i$ a specialist's forecast and $y$ the later outcome. For comparable past decisions $j$, learn a local blend using nonnegative recency weights $w_j$ and a small positive regularizer $\lambda$.

$$
\alpha_i=\operatorname{clip}_{[0,1]}
\frac{\sum_j w_j(e_{ij}-b_j)(y_j-b_j)}
{\lambda+\sum_j w_j(e_{ij}-b_j)^2},
\qquad p_i=b+\alpha_i(e_i-b).
$$

Measure each specialist's added value on later outcomes with $G_i=(y-p_{-i})^2-(y-p)^2$, where $p$ is the combined forecast and $p_{-i}$ omits that specialist. Positive gain favors reuse. Compare a compound with its simpler parts too.

### What might happen next?

Roll each candidate plan $\pi$ forward through the learned transition model. Average over plausible paths, including failure. Use the existing outcome signal $r$, discount $\gamma$ and planning horizon $L$.

$$
V(\pi\mid q)=\mathbb E_{q,\pi}\left[\sum_{k=0}^{L-1}\gamma^k r_{t+k}\right].
$$

Reconsider after each real step. Shorten unreliable rollouts when their forecasts stop improving on simpler ones.

### Is it worth finding out?

For a possible investigation $x$, estimate how much the answer $o$ could improve the best available decision. For a single step, $Q(q,a)$ is the expected existing outcome of choosing $a$ under belief $q$.

$$
\operatorname{VOI}(x)=
\mathbb E_{o\mid q,x}\!\left[\max_a Q(q_{x,o},a)\right]
-\max_a Q(q,a).
$$

Here $q_{x,o}$ is the belief after observing the answer. This expression assumes a free observation that leaves the world unchanged. For a trip, delay or other consequential inquiry, compare full plans that include its effects and elapsed time. An answer can reduce uncertainty without improving the decision.

### Where should the next unit of computation go?

$$
\operatorname{priority}_i=
\frac{\mathbb E[\text{loss avoided by doing work }i]}
{\epsilon+\mathbb E[\text{computation used by }i]}.
$$

Compare recall, extra experts, deeper simulation and replay against a cheaper alternative on the same forecast target. Keep some capacity for unfamiliar approaches. The observer can adjust these allocations and learning rates. This calculation does not change the world's rewards or permissions.

The destination is a fourth KEV that can combine specialists from three independently raised KEVs to solve an unfamiliar problem. Give it conflicting advice and incomplete information. Ask whether it discovers what to investigate, anticipates consequences, learns faster and keeps its earlier abilities. Compare stated probabilities with actual frequencies.

This takes precedence over the earlier build order. Keep the [body, memory and farm work](body-and-recall-directive.md) and [general intelligence goals](general-intelligence-directive.md) as references. The operator will evaluate this implementation separately.

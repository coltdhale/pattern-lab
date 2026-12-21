# Reward transfer into written cue selection

## Protocol specified before the run

Teach KEV from the reward for touching a single rendered glyph. Its top and bottom marks jointly determine that reward. Then present two objects and an invented text cue. One cue requests an object with the rewarded relationship and the other requests its opposite. Randomize meanings, row appearances, presentation order and the rewarded relationship's polarity per seed. The learner sees pixels, a cue, its chosen side and binary reward. The simulator supplies object crops and cue boundaries. No object class or correct side enters the learner.

Compare five arms with the same target learner and teaching trials. Use a frozen KEV outcome pathway, the same pathway with its learned conjunctions masked, a fresh policy, a KEV pathway exposed to unrelated rewards, and a simpler table that tracks rewards for all pairs of row activations. Give every arm the same visual row bank. Record the extra source training separately from the target interactions it might save.

Use twenty paired seeds 301 through 320. Each experienced arm gets 512 source interactions. Each arm gets up to 128 target interactions with the same independently chosen exploratory actions. Evaluate after 0, 1, 2, 4, 8, 16, 32, 64, and 128 interactions. On each frozen probe enumerate the balanced object identities, sides and cues with a background row withheld from training. Count every tie as a left choice. Count interactions to the first checkpoint at or above 80% confirmed at the next checkpoint. Report unreached runs separately. Compare mean accuracy over the nonzero checkpoints as a secondary measure.

Change the target relationship in a second run to use a previously irrelevant row. At frozen evaluation mask the transferred signal in an already trained policy to distinguish immediate reliance from the effect of masking throughout training. Publish per-seed curves and one traced decision. These experiments address reuse and its limits in a closed action space.

## Generation pilot

On separate seeds 401–420, collect 512 rewarded glyphs. Couple the background to an irrelevant visual row during training, leaving eight of sixteen legal whole glyphs unseen. Fit an empirical distribution of pixels in each row position. Give the cue policy eight target interactions. On 128 alternating cue requests per seed, sample eight candidates independently from the learned row distributions and return the candidate with the highest learned cue value. The generator receives neither a list of legal glyphs nor the answer key. Compare disabling the source pathway throughout training, unguided draws, and retrieving previously rewarded examples. Count exact whole-image novelty relative to all full-size training glyphs, cue correctness, both together and the number of distinct outputs. Score omitted outputs as failures. This pilot supplies row boundaries, a fixed raster size and a bounded sampling rule.

## Follow-up specified after the first trial

Repeat on paired seeds 321–340. Add an adaptive choice policy that fits both the transfer and direct reward predictors. For each executed action, accumulate the difference in their squared probability errors before either receives that reward. Use the predictor with the smaller cumulative error to score future choices. Break ties in favor of transfer. Compare with always using transfer and always using direct learning under the original budgets and success criterion. This rule has access only to the stream of selected actions and observed rewards.

## Sampling budget follow-up

On seeds 421–440, hold the learned policy and each request's candidate stream fixed. Compare the highest-ranked image in prefixes of 1, 2, 4, 8, 16, 32 and 64 draws. Score correctness, novelty, their intersection and the number of distinct unseen correct glyphs per seed. Each seed has eight possible unseen images. Repeated successes with the same image count only once toward diversity.

## Diversity follow-up

On fresh seeds 441–460, use identical batches of 32 candidates per request. Compare the highest scoring sample with the first sample whose estimated reward probability exceeds 0.5. Use the highest scoring candidate if all logits are nonpositive. Neither selection rule can inspect the training-image set, desired category or novelty score.

## Findings

A frozen reward pathway saved target interactions when the old visual relationship still mattered. It cost target interactions when the relevant row changed. On the ordinary transfer task, a table of visual row pairs provided the same savings. The source pathway and table each received 512 additional touch outcomes. Every arm had the same row bank and the same target interactions. The gain is a reduction in **additional** experience for a related task.

| Target and policy | Success after 8 target interactions | Median target interactions to confirmed 80%, among runs reaching it | Runs reaching criterion |
| --- | ---: | ---: | ---: |
| Same relationship, KEV | 100.0% | 2 | 20/20 |
| Same relationship, fresh | 74.9% | 16 | 20/20 |
| Same relationship, pair table | 100.0% | 2 | 20/20 |
| Changed relationship, KEV | 64.8% | 64 | 19/20 |
| Changed relationship, fresh | 75.7% | 16 | 20/20 |
| Changed relationship, pair table | 64.8% | 64 | 19/20 |

Masking source models throughout training and shuffling source rewards both reproduced the fresh policy's scores. Masking only at the eight-interaction probe reduced the intact policy's mean from 100% to 72.9% on the related task. Averaged over the eight nonzero checkpoints, the paired advantage over fresh was 16.2 percentage points on the related task and −8.0 on the changed task. Percentile bootstrap intervals over the twenty seed differences were [15.2, 17.1] and [−8.6, −7.4] points respectively, using 10,000 resamples and seed 17. Resampling seeds keeps the many correlated probes from one world together. [Per-seed curves and example decisions](../experiments/reward-transfer/primary.json)

On the fresh adaptive cohort, feedback-based selection retained the two-interaction median when the relationship stayed useful. When it changed, the adaptive policy reached criterion in 19/20 runs with a median of 16 among those runs. Always using transfer reached it in 18/20 with a median of 64. Fresh learning reached it in 20/20 with a median of 16. Over the nonzero checkpoints, adaptive selection still trailed fresh learning by 2.0 points on the changed task. One initially useful feature can be costly to trust, even when several hundred prior experiences support it. [Adaptive cohort](../experiments/reward-transfer/adaptive.json)

### Generation

Each run had eight previously seen and eight previously unseen legal four-row glyphs. A request counted as both novel and correct only when the emitted pixels differed from every training glyph and the private evaluator verified the cue. The following counts pool 2,560 requests per policy over twenty independent seeds. Distinct counts are averaged within a seed.

| Policy | Correct | Both novel and correct | Distinct novel correct glyphs per seed (of 8) |
| --- | ---: | ---: | ---: |
| Learned pathway, eight draws | 2,548 | 1,097 | 7.2 |
| Pair table, eight draws | 2,548 | 1,097 | 7.2 |
| Masked pathway, eight draws | 1,827 | 584 | 4.6 |
| One unguided draw | 1,302 | 680 | 7.9 |
| Retrieve a rewarded image | 2,368 | 0 | 0 |

For example, in seed 401 the generator assembled this previously unseen image for the cue `zav`. Its decision used the learned cue values. Only the evaluator checked novelty.

~~~text
#....#
##.#.#
##..##
##.###
~~~

[Generation results](../experiments/reward-transfer/generation.json)

### Where repeated searching fails

Raising the candidate budget increased cue accuracy while concentrating output on a few familiar patterns. With four candidates, cue accuracy was 93.3% and the generator covered all eight unseen correct glyphs per seed on average. With 64 candidates it reached 100% accuracy but covered only 1.1. Sampling more candidates and always choosing the maximum amplified small preferences in the learned scores. [Budget sweep](../experiments/reward-transfer/budget.json)

On a further twenty seeds with the same 32 draws available to each policy, selecting the first positive prediction produced 1,276 novel correct outputs versus 513 with maximum-score selection. Both scored 2,560/2,560 for cue correctness. Distinct unseen coverage rose from 3.45 to all eight glyphs per seed. This improvement uses the score alone and requires no novelty lookup during generation. [Diversity comparison](../experiments/reward-transfer/diversity.json)

### Interpretation and limits

The experiment demonstrates conditional generation of small new images from prior visual experience. The row sampler proposes pixels and the transferred reward predictor guides selection. Each cue is an opaque lookup key with an arbitrary learned meaning. The simulator supplies object boundaries, an action set of two sides, a fixed image size and a transferable relation based on visual rows. The generation space contains only sixteen legal outputs per seed. There is no test here of continuous scenes, acquisition of a drawing operation, natural-language instructions, or generation beyond recombinations of observed rows. A pair table's matching performance is a reason to demand a harder task before attributing an advantage to network growth.

## Reproduction

Build the repository image and run the following modules in a fresh restricted container for each run. All experiments use generated inputs and bounded loops. Both example entry points write JSON to standard output. Target training uses random exploration with the same action schedule in every arm. Frozen evaluation scores all 64 ordered choice probes per checkpoint. Each probe starts with its cue and two supplied object crops. The source pathway is read-only throughout the target trial.

~~~sh
docker build -t kev-reward-trials .
run_kev_trial() {
    docker run --rm --network none --read-only --cap-drop ALL \
        --security-opt no-new-privileges:true --pids-limit 64 --memory 512m --cpus 1 \
        --user 10001:10001 --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
        kev-reward-trials timeout 300 python "$@"
}
run_kev_trial -m examples.reward_transfer
run_kev_trial -m examples.reward_transfer --adaptive
run_kev_trial -m examples.glyph_generation
run_kev_trial -m examples.glyph_generation --sweep
run_kev_trial -m examples.glyph_generation --diversify
run_kev_trial -m unittest discover -s tests
~~~

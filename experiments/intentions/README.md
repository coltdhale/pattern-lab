# Persistent recall experiment

Run paired disposable copies with the same private source archive and image.

```sh
python3 ops/lineage.py trial pre-repack --steps 150 --variant intent --history
python3 ops/lineage.py trial pre-repack --steps 150 --variant masked --history
```

Both workers import the same historical observations, calculate candidate paths and preserve a selected evidence ID per stream. The planner searches recorded directed transitions between observed positions. The first action must appear in the current menu. Later steps are reconsidered after every observation. A conflicting current binding interrupts reuse. The simulator supplies the goal and role labels. This first version assumes two positional sensor channels and uses bounded searches.

The masked worker withholds the selected sequence of action symbols while keeping ordinary recalled episodes and one-step transition predictions. Both copies continue learning. A proposal counts whenever there is a first step. Agreement means that KEV selected that action. The comparison records agreement even when the proposal is hidden. Reuse counts consecutive commitments to the same evidence. A difference between trajectories cannot identify the cause of any single action.

The initial 300-choice development pilot let route symbols displace some other memories. Its visible arm delivered 0/4 with 8/148 agreements and its masked arm delivered 0/3 with 7/100 agreements. The next comparison preserves the same initial feature allocation for the other memories. The copies can encounter different requests. Use separate histories and assigned distant requests for confirmation. These pilots do not meet the directive's promotion rule.

The later 150-choice run delivered 2 of 4 requests with visible steps and 0 of 2 with hidden steps. First-step agreements were 7 of 77 and 7 of 80. The visible arm reused its evidence 68 times. The [assigned comparison](../return-study/README.md) addressed the different opportunities and tested a separate relational forecast.

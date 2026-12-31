# Kev and Willow Vale • implementation checklist

The first 1,000 confirmed Unity actions are the reference run. All changes below are proposals for an isolated follow-up. A checked box means code exists. It says nothing about runtime performance.

## Kev repository

- [ ] Preserve the existing lifetime, anonymous motor assignments, supervisor isolation and Central's final choice.
- [ ] Accept the current client and a revisioned client. Correlate commands with physical receipts, deduplicate retries, and distinguish a new body from a transport reconnect.
- [ ] Estimate place from local motion and heading. Keep range, light, color, audio, touch, internal state and odometry distinguishable. Keep hidden world answers out.
- [ ] Pool similar action contexts. Track visible features through short absences. Keep predicted sights separate from the observations used to verify them.
- [ ] Learn the motor model from confirmed effects, detect changing controls, and compare spatial, temporal and intervention memories.
- [ ] Search bounded numeric equations, score predictions before fitting, retain useful rules, and report out-of-sample error.
- [ ] Generate persistent experiments, compare explanations with matched controls, and return to unfinished investigations over observed transitions.
- [ ] Account for changes in energy and other bodily needs. Let Central choose among predicted outcomes without a hand-coded motor preference.
- [ ] Allocate research time across the three advisers and expose proposals, choices, evidence, prediction quality and interrupted actions.
- [ ] Supply a reproducible comparison procedure, regression cases and a separate Unity handoff.

## Separate Unity repository and validation

- [ ] Implement the client contract, physical changes, interactive objects, isolated save slots and evaluation scenes in the world handoff.
- [ ] Verify the bridge, checkpoint/resume, sensor privacy, forecasts and controlled comparisons in disposable lifetimes.
- [ ] Review behaviour and regression evidence before any live release.

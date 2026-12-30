# Sensing and research in the playground

The generation 2 project starts from an empty relational learner. It has its own lifetime and telemetry volumes. The archived unified resident is never used as a teacher or mounted by the new resident.

## Running the existing installation

Use `KEV_PAIR=generation2 KEV_VAULT=/mnt/data/kev-lifetimes bash ops/update-residents.sh active` to upgrade the new installation. The Compose override is `docker-compose.generation2.yml`. Keep the observer on the same project feed by setting `KEV_LIVE_PROJECT=kev-generation2` when using `docker-compose.unified.yml`. The default generation 2 speed is 10×. A step advances the simulated duration of its scheduled wait. The host may fall behind this target without advancing physiology during a computation or a save.

Garden inputs are horizontal and vertical position, light, energy, digestive fullness and current effort. The last two readings require extended sensing. The learner sees neither the physical equations nor the evaluator's record of the world. It can learn from the way readings change at different delays and test predicted conditions. The existing curiosity and assignment feedback are unchanged.

## Who decides

Central KEV owns the legal menu. It assigns a researcher extra computation by adding an uncertainty allowance to measured forecast quality. The other researchers keep running their preferred methods. Each has separate bounded experience and method scores stored in the same checkpoint.

* Observer compares local forecasts with four and 32 preceding controls.
* Experimental compares recent and branching transition models and candidate forecasts from paired replicas.
* Creative transfers a continuation across locations, reverses a pair or joins two fragments around a shared action. Novelty and support rank ideas for rehearsal. Novelty never pays an action reward.

After at least 48 playground steps, a checkpoint outside an assignment can run two temporary copies. The copies start from the complete learner database and use observed transitions with the same starting scene and different first controls. They share one CPU through the event loop. Each uses at most six simulated choices. Incomplete four-step comparisons and ties confer no winner. The winning branch can propose predictions for matching places and actions. The real learner never imports a simulated observation, reward or database. Copies are spaced by at least 192 real choices and pause above a 2 GiB learner database. The compact models continue learning.

Free-play grades use the discounted mean over four real rewards with discount 0.9. Incomplete windows at a boundary are discarded. Assignments grade signed terminal outcomes once per method, averaging across its predictions. Gain is the squared error of Central's baseline minus the squared error of the forecast, both frozen before action. A method needs five grades, positive cumulative gain and positive recent gain. The three votes together change each score by at most 0.12. Eligibility is reversible. Better prediction on taken actions does not establish that alternative actions would have worked.

`KEV_RESEARCH=shadow` runs research with zero adjustment. `off` disables it. The specialist mixture, sensory conditions and delayed recall have separate settings.

## Reading the record

The dashboard counts playground choices. An open assignment can have no known route. A self-study route means the selected control matched a proposed path, and a deferred question means a target was open while the selected action was outside its proposed paths. A matching step alone cannot show causation. The score table displays held-fixed comparisons and distinguishes probes, ties and routing overrides.

Each private playground journal entry includes the worker's observed inputs, the action menu, score components, forecasts, the selected action and outcome. The supervisor adds a separate before and after record to the journal only. A rehearsal is recorded on the next real playground choice. The live dashboard shows a rolling 256-choice window and totals since tracking began. The journal rotates after durable checkpoints near 448 MiB. Generation 2 allows 16 sealed segments. The resident stops at the hard active-file or free-space limit instead of deleting history. Use `ops/lineage.py capture` and `verify` for private archives.

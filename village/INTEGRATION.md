# Resident integration

The live deployment uses the existing generation 2 volume with `docker-compose.village.yml` appended to the generation 2 Compose files. The override mounts one local socket directory at `/bridge`. The container retains network isolation. The SSH account runs `server/link.py` and `server/kev_adapter.py` from `~/kev-unity`. The host directory `~/kev-unity/run` is owned by the resident UID 10001 and the SSH user's group with mode 2750. The socket has mode 0660. The revised relay accepts a single protocol-2 or protocol-3 observation per line, at most 8192 bytes, and emits a response tagged with the request tick. No credential is stored in the project.

For a future update use `ops/update-residents.sh` with the existing mixture mode. It preserves the current mount across rebuilds. Keep the installed relay in sync with the files under `village/server`. After handoff, starting the lifetime without its bridge mount will halt startup to protect the old world from accidental reactivation.

The resident supervisor pairs observations with confirmed physical receipts. The typed body representation and Central implementation are described in the [architecture checklist](KEV-CHECKLIST.md). The Compose override selects `KEV_EMBODIMENT=active` by default for a future deployment. Use `shadow` to grade predictions without changing the old ranking or `off` to bypass Central. All three settings use the revised bridge. Protocol 3 requires the [client changes](WORLD-CODEX-PROMPT.md). The included Windows client still uses protocol 2.

The public feed omits the motor wiring, body ID and raw images. Trials belong in disposable containers. Never inject synthetic frames into the live socket.

`python3 -B village/check_link.py` exercises a temporary relay with no resident. `village/smoke.py` requires a disposable resident image with the project under /test, PYTHONPATH set to /app:/test/server, KEV_VILLAGE=/bridge, a temporary isolated /data lifetime, and tmpfs mounts at /bridge and /feed. It drives synthetic observations, checks confirmed and missing receipts and verifies the previous world stays frozen through restart.

## Relationship to the 644 scenarios

These are related requirements from `ucee/scenarios/catalog.csv`. No delivery, scripted action, simulated frame, or viewer track counts as a benchmark pass.

| Requirement | What the body can supply | What the actual scenario still requires |
|---|---|---|
| U01-01 Visual perception | First-person imagery and light changes | Damaged crates, precise localization and shadow controls |
| U01-02 Auditory perception | Directional environmental sound bands | Timed fan and chime recordings and 150 ms localization |
| U01-09 Proprioception | Movement, grounding and contact | Arm joints, link lengths and independent tool position measurements |
| U01-11 Sensory integration | Camera and range observations | Controlled occlusion and calibrated uncertainty estimates |
| U01-14 Object permanence | Moving occluder and independent track telemetry | Two identifiable targets, concealed paths and a scored prediction by Kev |
| U04-08 Spatial memory | Movable viewpoint and landmarks | Held-out target placement and a scored return route |
| U25-01 Environmental adaptation | Changing illumination, fog and movement cost | Unseen layouts and a baseline for safe delivery performance |
| U30-23 Physical embodiment | A virtual moving body with interaction | Matched manipulation tasks in both interfaces and a transfer comparison |

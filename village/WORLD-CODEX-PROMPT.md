# Prompt for the Codex editing Willow Vale on Windows

Work in the Unity project only. Preserve the current Windows 11 project, settings, saved AI body and manual/demo modes. Save a recoverable version before editing. Make source changes only. Leave the running resident, SSH host, Python code and deployed player alone. Save test cases for later. Do not execute tests, build, connect, or deploy yet.

## First change the physical rules

Read `Assets/Village.cs`, `Assets/VillageSenses.cs` and `Assets/VillageConnection.cs`. Trace the 0.18-second motor burst, including all substeps. In the current code, effort counts translation and turning. An otherwise stationary jump gets idle recovery, the one-time jump debit is clamped at zero, and later airborne substeps can refill energy. A held or rejected input can look like quiet rest. Separate attempted input, actual exertion, physical contact and recharge.

- Compute actual cost once per performed action, with time-based movement cost integrated consistently across substeps. Check that energy is sufficient before starting a costly jump. Only a real takeoff gets the one-time debit. Disallow free repeated takeoffs at zero energy.
- Support quiet grounded recovery. An active jump, airborne interval or landing should not earn a full resting interval. Account for partial intervals without granting an extra frame of recovery. Preserve a physically feasible way to recover at zero, with limited basic movement if needed. Do not insert a rest command or take over the agent.
- Keep ordinary physical interactions discoverable. Preserve all nine existing motor combinations, including no input, in the same protocol. Do not add a dedicated jump reward, hunger penalty, preferred control, pathfinding, auto-aim or a scripted recovery sequence. Make a failed attempt observable through its real physical consequences.
- Keep the energy change independently switchable from other world changes. The first comparison must isolate this mechanism.

## Preserve honest sensing and continuity

Keep protocol 2 available for the currently deployed relay. Make version 3 an explicit opt-in for the matching upgraded relay. Keep SSH batch mode, strict host checking, one request outstanding, one JSON line under 8192 bytes, and responses of the form `[tick, command]`. Never transmit credentials.

Protocol 3 carries exactly the existing fields plus `body`, `revision` and `organs`. Use the following example as a schema. Replace the retina placeholder with 1280 base64 characters encoding exactly 960 RGB bytes.

```json
{"protocol":3,"tick":57,"applied":123,"body":"0123456789abcdef0123456789abcdef","revision":42,"organs":[0,0,0,0,0,0],"energy":0.52,"grounded":true,"contact":false,"left":4.2,"front":8,"right":1.1,"flow":[0,0,0],"ears":[0,0,0,0,0,0],"sight":[],"retina":"<20x16 RGB24>","daylight":0.7,"rain":0,"stage":0,"deliveries":0,"item":"Empty"}
```

- Keep `tick` increasing per request. The other counters are nonnegative 32-bit signed integers. `body` is 32 lowercase hexadecimal characters, unique to one continuous AI save. Persist it and the last confirmed `revision`, `applied`, simulation state, and cached observation together. A teleport, rollback, fresh slot or discontinuous manual takeover gets a new identity. A network reconnect or pause preserves the identity.
- Apply only commands with a matching body, `basis == revision`, and `seq > applied`. A nonzero command looks like `{"body":"0123456789abcdef0123456789abcdef","basis":42,"seq":124,"move":0,"turn":0,"jump":false,"use":false}`. This is a real 0.18-second burst even when all motor fields are zero. `seq: 0` is transport idle and must never advance time, physics or energy. It can omit body and basis. Accept sequence gaps. Reject duplicates, stale ticks and invalid numeric bounds.
- Complete one accepted burst exactly once, then set `applied` to its sequence and increment revision once. Freeze the scene between bursts. Repeated polls change only tick. Preserve the cached flow, contact and pixels until a new burst finishes. Pausing, opening F2 or reconnecting must not call a reset that loses an unfinished burst or its receipt. Save at consistent boundaries and resume without replaying a debit.
- `organs` is six finite readings in [0,1] ordered by carried load, strain, hunger, thirst, thermal stress and touch intensity. Use zero for absent mechanisms. Keep these mechanisms independently switchable. Do not synthesize needs to force behavior.
- Preserve local body flow in the previous heading frame as [right displacement / 4, forward displacement / 4, yaw change in degrees / 180], clamped to [-1,1]. Keep three ranges in metres from 0 to 30, six normalized simulated audio bands, and at most six visible, occlusion-tested sight triples [hue, local right / 30, local forward / 30]. No hidden positions, entity IDs, targets, distances to goals, recommended actions or reward labels. Keep HUD elements out of the retina.
- Keep the legacy stage, item and deliveries fields for supervisor diagnostics. Item must match stage 0–5 in order as Empty, Seed, Watering can, Empty, Produce, Parcel. General interactions outside that sequence should leave the telemetry consistent.

## Independent later world features

Provide separate switches and disposable save slots for a movable object, a persistent switch and door, an occluder, and a resource that affects future physical capability after a delay. Enable discovery in several orders. Keep hidden evaluator logs local and out of the wire. Record action opportunities, actual takeoff, contact, landing, energy before and after, paid cost and recovery by revision. Record the starting layout and seed so another run can repeat it.

Save cases covering full and empty energy, repeated grounded jumps, midair jump attempts, quiet rest, landing during another control, different frame rates, dropped replies, duplicate packets, reconnect mid-burst, interrupted save and restore, and occluded objects. Return a file list, assumptions, protocol selection instructions, and remaining work. Keep everything unexecuted until I request validation.

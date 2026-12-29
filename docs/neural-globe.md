# Neural globe

The observer at `/` and `/farm/` groups the current feed by depth and angular position. White points identify recent activations. The rays from the core illustrate activity. Use **Trace inputs** to see recorded dependencies.

Open **Studio** beside the globe or go to `/neural-globe.html` for the editable scene. This scene starts with mock data. Changes stay in each open studio and never reach the resident. Save a snapshot with **All data (JSON) → Show current** and copy the result. Paste it back and select **Apply** to restore it.

Run the standalone studio with `python3 observer/server.py` and open `http://127.0.0.1:8000/neural-globe.html`. The deployed Docker observer uses host port 8014. Both expose the service on host loopback.

## Commands

Use a name, a group, `core`, `layer2`, or a coordinate as an endpoint. Coordinates are local to the rotating layer. Use degrees in `[layer,latitude,longitude]` or a nonzero direction in `[layer,x,y,z]`. Firing samples up to 12 members per group or layer. A hop takes one second and outgoing hops start on first arrival.

Paste the following into the command box or pass it to `window.brain.send(...)` in the studio.

```json
{"ops":[
  {"op":"layer","id":4,"r":4.4,"speed":0.05,"color":"#ff941d"},
  {"op":"node","id":"Z","at":[4,1,0,1]},
  {"op":"cluster","name":"vis","at":[2,0,0],"size":20,"count":200},
  {"op":"group","name":"pair","members":["B","Z"]},
  {"op":"set","target":"pair","color":"#ffcc55","size":2},
  {"op":"move","target":"Z","by":[10,25]},
  {"op":"move","target":"C","to":[1,-30,-60]},
  {"op":"fire","path":"A->pair"},
  {"op":"fire","edges":[["H","K"],["K","F"]]},
  {"op":"fire","tree":{"A":{"B":{"H":{},"C":{}},"F":{}}}},
  {"op":"remove","target":"vis"}
]}
```

Use `window.brain.data()` to export the current layers, nodes, groups and saved commands. To replace the entire scene, pass that snapshot as the `data` property of a `load` operation.

## Local broadcast

With a studio tab open, run the following on the deployment host.

```sh
curl -H 'Content-Type: application/json' \
  -d '{"ops":[{"op":"set","target":"G","color":"#00eeee","size":3},{"op":"fire","path":"A->B->G"}]}' \
  http://127.0.0.1:8014/api/commands
```

Set `API_KEY` before starting the server or recreating the observer to require a matching `X-API-Key` or bearer token on POST. The key protects writes. The event stream is readable by studio viewers. Send only visual data.

HTTP 202 reports the number of subscribed connections queued for delivery on `/api/events`. Each studio resolves the commands against its own data and reports errors locally. Events are ephemeral. A new tab starts with the demo. Send a `load` operation to synchronize the current tabs.

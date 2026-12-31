# KevVillage for Windows

## Connect the existing project

1. Stop Play mode and close Unity. Keep a copy of your existing project. Extract the scripts update beside it, then copy the three C# files inside `Assets` into the project's existing `Assets` folder. Replace the matching scripts and keep their Unity metadata. Leave just one copy of each script in the project.
2. Reopen the project with Unity Hub. Open `Assets/Scenes/SampleScene.unity` and press Play. Click inside the Game view. The player starts in manual mode.
3. Press F2, enter the same SSH destination you verified when setting up Windows, and click **Save and connect**. A working SSH alias is fine. Keep Tailscale and Windows OpenSSH available. The client uses your Windows SSH keys and verified host entry. It never prompts for a password.
4. Check **Last applied** in the Game view and **Executed** under Willow Vale on the observatory. The SSH connection alone does not confirm movement. Kev can finish an existing request before accepting the new body. Initial loading and checkpoint saves may take several seconds.

For a separate project, extract the full archive in a new writable folder. In Unity Hub add the folder containing Assets, Packages and ProjectSettings. Open it with the installed compatible editor and follow steps 2–4. The included project targets Unity 2020.3.49f1. To make a standalone player, use **Village → Build Windows** in the editor, then launch `Player/KevVillage.exe`. The earlier launcher can reopen its cached player, which uses an older protocol. Use the editor or a fresh build. The Windows build requires the Windows build target.

## Handoff and controls

**The first confirmed action retires the previous world.** Its archived state stays on the server. After the switch, disconnecting, pausing or closing Unity leaves Kev waiting for this body. No backup pilot takes over. Use just one Unity instance. Resume in the same project and player type so Unity can find the local save.

- 1, 2 and 3 switch between eyes, follow and free camera. In free view use I, J, K, L, U and O to fly, plus right-drag to look. Spectator controls never aim Kev's camera.
- H toggles the display. P pauses or resumes. F2 opens connection settings. Tab leaves AI mode for manual, then demo, then the connection dialog. Manual controls are W/S, A/D, E and Space.
- Keyboard and demo sessions are separate. Only AI mode talks to the resident. The local AI save includes position, facing, inventory progress, deliveries, energy, crop timer and simulation clock. Editor and standalone player saves can differ. The lifetime, learning history and motor assignments remain on the server.
- If **Last applied** stays at zero, check the displayed connection error and test the same SSH target from Windows Terminal with `ssh -o BatchMode=yes -o StrictHostKeyChecking=yes YOUR_TARGET whoami`. Verify the trusted host entry and the SSH key for the same Windows user. The server runs `cd ~/kev-unity && python3 -u link.py worker` over SSH. Windows needs no Python relay.

## What the resident receives

The camera renders a separate 20 × 16 RGB image. The adapter reduces it to a 10 × 8 contrast grid, brightness and six RGB patches. It also sends local color and depth samples of visible landmarks, three obstacle distances, motion, ground and collision contact, energy, and three simulated sound bands per ear. Audio comes from the game mix. The laptop microphone and webcam are unused.

Light, fog, rain, a passing wagon and plant growth change the scene. Rain also affects walking. A day lasts six simulated minutes. The simulation holds between 0.18-second motor commands, so a day can take longer in real time. Spectator labels, the objective marker, target directions, world coordinates and progress counters stay out of the learner's observations.

Kev has nine anonymous controls. The wiring is shuffled once and retained. Each control drives a short movement, turn, combined movement, jump, interaction or rest. The bridge has no pathfinding or scripted solution. A completed command is acknowledged before the existing resident experience handler receives the physical consequence. Stage progress and verified uses are counted independently of the resident's normal curiosity feedback.

The observatory estimates recent occlusions from color, visible depth and self-motion for up to 50 observations. The tracker can confuse similar or moving objects. Its estimates are withheld from the learner. Reacquiring a track alone cannot establish that Kev remembered the object.

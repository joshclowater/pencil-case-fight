# Scene wiring by hand

**Pencil Case > Set Up Project** does all of this. Use this page if it fails, or to see what it made.

## Project settings
1. **Project Settings > Player > Active Input Handling:** Input System Package (New). Restart Unity.
2. **Project Settings > Graphics > Default Render Pipeline:** `Settings/URP.asset`. Create one with *Create > Rendering > URP Asset (with Universal Renderer)*.

## Art import (`Art/`)
All images: Texture Type **Sprite**, Mode **Single**, Pixels Per Unit **100**, Mesh Type **Full Rect**.
- Pivot **Bottom** for everything in `Heroes`, and for `Grunt`, `Brute`, `Boss`, `Dummy`.
- Pivot **Center** for the rest. `Paper` also needs Wrap Mode **Repeat**.

## Assets
| Asset | How |
|---|---|
| `Materials/Cutout.mat` | New material using shader `PencilCase/Cutout` |
| `Config/Hero_*.asset` (4) | *Create > Pencil Case > Character Profile*. Set name, sliders and sprite |
| `Config/GameConfig.asset` | *Create > Pencil Case > Game Config*. Its move, enemy and wave numbers come from `DefaultContent.cs`, so let the setup command make this one |
| `Prefabs/SeatInput.prefab` | Empty object with **Player Input** and **Seat Input** |

**Player Input** on the prefab: Actions `PencilCase`, Default Map `Gameplay`, Auto-Switch **off**, Behavior **Invoke C Sharp Events**.

## Scene `Scenes/Game.unity`
| Object | Components |
|---|---|
| `Main Camera` | Camera (tag MainCamera), Audio Listener |
| `Game` | Player Input Manager, Input Hub, Game Runner |

- **Player Input Manager:** Notification **Invoke C Sharp Events**, Join Behavior **Join Players Manually**, Player Prefab `SeatInput`.
- **Game Runner:** Config `GameConfig`, Game Camera `Main Camera`. Tick **Start In Training** to begin in the training room.

Add the scene to **File > Build Profiles**. Fighters, floor and HUD are created when you press Play.

## If something is off
| Symptom | Cause |
|---|---|
| No button does anything | Active Input Handling is still the old system, or Unity was not restarted |
| A Bluetooth pad is ignored | Check *Window > Analysis > Input Debugger*. If it is not listed, allow Unity under macOS *Privacy & Security > Input Monitoring*, or use USB |
| Characters are pink | `Cutout.mat` lost its shader, or no URP asset is assigned |

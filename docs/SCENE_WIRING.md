# Scene wiring by hand

**Pencil Case > Set Up Project** does all of this. Use this page if it fails, or to see what it made.

## Project settings
1. **Project Settings > Player > Active Input Handling:** Input System Package (New). Restart Unity.
2. **Project Settings > Player > Color Space:** Linear. The light needs it.
3. **Project Settings > Graphics > Default Render Pipeline:** `Settings/URP.asset`. Create one with *Create > Rendering > URP Asset (with Universal Renderer)*.

On `Settings/URP.asset`: MSAA **4x**, main light shadow resolution **4096**, shadow distance **40**, one cascade, soft shadows **on, High**. On the renderer that belongs to it: Post-processing **on**.

## Art import (`Art/`)
All images outside `Diorama`: Texture Type **Sprite**, Mode **Single**, Pixels Per Unit **100**, Mesh Type **Full Rect**.
- Pivot **Bottom** for everything in `Heroes`, **Custom** (0.79, 0.94) for `Foot` and (0.78, 0.97) for `Claw`, **Center** for the rest.
- `Danger` also needs a sprite border of 40 on every side.
- `Intro/*When` hold numbers and not colours: **sRGB** off, no mipmaps, Compression **None**, and on Standalone the format **R 16 bit**.

In `Diorama`:
- **`*Normal.jpg`:** Texture Type **Normal map**. The rest: **Default**.
- **Wrap Mode:** **Clamp**. `Backdrops`: Max Size **4096**, no mipmaps. Normal maps: Max Size **1024**.
- **Web tab:** override on, Format **RGB(A) Crunched DXT1/DXT5**, Quality **75**, same Max Size. Not for normal maps and `SunMap`. This only makes the browser version smaller; `WebTextures.cs` does it for new pictures.
- **`Props/*.fbx`:** no animation, cameras or lights. Under *Materials*, map `Matte`, `Satin`, `Gloss` and `Metal` to `Materials/Finishes`.

## Sound import (`Audio/`)
- **`Sfx`:** Load Type **Decompress On Load**, Compression **PCM**.
- **`*Music.wav`:** Load Type **Compressed In Memory**, Compression **Vorbis**, Quality **60**.
- **Project Settings > Audio > DSP Buffer Size:** **Good latency**, so hits are heard when they land.

## Assets
| Asset | How |
|---|---|
| `Materials/Cutout.mat` | New material using shader `PencilCase/Cutout` |
| `Materials/Puppet.mat` | New material using shader `PencilCase/Puppet` |
| `Materials/Finishes/*.mat` (4) | New materials using shader `PencilCase/Diorama`. They need Render Queue **Transparent**, so that props sort with the characters |
| `Materials/PhotoGround.mat`, `Photo.mat`, `PhotoCard.mat` | New materials using `PencilCase/Photo`: Kind **Floor**, **Solid** and **Card**. The last two need Render Queue **Transparent**, and the card Depth test **Always** |
| `Materials/Page.mat` | New material using shader `PencilCase/Page` |
| `Materials/Backdrop.mat`, `Materials/Edge.mat` | New materials using `PencilCase/Backdrop` and `PencilCase/Edge` |
| `Settings/Film.asset` | Volume profile with **Depth Of Field** (Bokeh, focus 20, focal length 300, aperture 5.6) and a light **Vignette** |
| `Config/Rigs/*.asset` (18) | *Create > Pencil Case > Puppet Rig*. The joints come from `RigDefaults.cs`, so let the setup command make these |
| `Config/Hero_*.asset` (4) | *Create > Pencil Case > Character Profile*. Set name, sliders, portrait sprite, sticker (from `Art/Results`) and rig |
| `Config/GameConfig.asset` | *Create > Pencil Case > Game Config*. Its move, enemy and wave numbers come from `DefaultContent.cs` and its volumes from `SoundDefaults.cs`, so let the setup command make this one |
| `Prefabs/SeatInput.prefab` | Empty object with **Player Input** and **Seat Input** |

**Player Input** on the prefab: Actions `PencilCase`, Default Map `Gameplay`, Auto-Switch **off**, Behavior **Invoke C Sharp Events**.

## Scene `Scenes/Game.unity`
| Object | Components |
|---|---|
| `Main Camera` | Camera (tag MainCamera), Audio Listener |
| `Game` | Player Input Manager, Input Hub, Game Runner |

- **Player Input Manager:** Notification **Invoke C Sharp Events**, Join Behavior **Join Players Manually**, Player Prefab `SeatInput`.
- **Game Runner:** Config `GameConfig`, Game Camera `Main Camera`. Tick **Start In Training** to begin in the training room.

Add the scene to **File > Build Profiles**. Fighters, classroom, light and HUD are created when you press Play.

## If something is off
| Symptom | Cause |
|---|---|
| No button does anything | Active Input Handling is still the old system, or Unity was not restarted |
| A Bluetooth pad is ignored | Check *Window > Analysis > Input Debugger*. If it is not listed, allow Unity under macOS *Privacy & Security > Input Monitoring*, or use USB |
| "A character has no rig" in the Console | Run **Pencil Case > Set Up Project**, or set the rig on the hero or enemy |
| Coloured boxes instead of props | A model is missing. The Console says which. Run **Pencil Case > Set Up Project** |
| Everything is dark and harsh | Color Space is still Gamma |
| Characters are pink | `Puppet.mat`, `Cutout.mat` or `Edge.mat` lost its shader, or no URP asset is assigned |

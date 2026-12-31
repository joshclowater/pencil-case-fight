# Pencil Case Fight

A kid-friendly couch co-op belt-scroller for 1 to 4 players. A villain stole the pencil case; four sketchbook heroes go and get it back.

- **Engine:** Unity 6000.3.31f1 (6.3 LTS), 3D URP, Input System
- **Release order:** Mac prototype, then Steam, then Xbox (GDK). There is no Xbox code yet.

## Play

1. Open this folder from Unity Hub with **6000.3.31f1**.
2. Open **Pencil Case > Open Game Scene** and press **Play**.
3. Press **A** on an Xbox pad, or **Space** on the keyboard.

If the scene is missing, run **Pencil Case > Set Up Project** first. It only creates what is missing and never overwrites your tuning.

| | Xbox pad | Keyboard 1 | Keyboard 2 |
|---|---|---|---|
| Join | A or Menu | Space | . |
| Move | Stick / D-pad | WASD | Arrows |
| Attack | X | F | , |
| Jump | A | Space | . |
| Ultimate | Y | G | / |
| Dodge / Block | B or RB | H or Left Shift | M or Right Shift |
| Swap hero | LB | Q | N |
| How to Play (on the title screen) | Y | Tab | |
| Pause (tap) / leave (hold 2 s) | Menu | Tab | Enter |

- **Dodge or Block:** with a direction held it dodges, without one it blocks.
- **Attack:** always goes the way you are facing. You stay put unless you also push forward.
- **Launcher / sweep:** flick up or down, then Attack. In the air, flick down and Attack to dive.
- **Dash-Attack:** Attack during a dodge.
- **Ultimate:** needs a full blue bar and an enemy on screen. Pressed before the bar is full, nothing happens except that the bar shakes.
- **Back to the title:** the last player holds Menu, Tab or Enter.
- **Revive:** stand next to a teammate who is down.
- **Big enemies:** they shrug off hits and swing right through them. Block or dodge first, then hit them while they are tired.

**F1** shows the real hit boxes and state. **F2** switches between the stage and a training room.

## Tune

Everything is in `Assets/_Project/Config` and can be changed while playing.

- **Hero_*.asset:** the four sliders for each hero. These are the only gameplay differences between heroes.
- **GameConfig.asset > Sound:** overall sound and music volume, and the clips and volume of every sound.
- **GameConfig.asset > Content:** shared health, move timings, enemies, waves, and `WaveMultiplier` for 1 to 4 players.
- **How enemies take hits** (Content > Enemies): `Stubborn` swings through everything until it is tired, `TiredTicks` is how long that opening lasts, and `CommitFrom` on a move is the moment light hits stop interrupting it.

### The level

The whole stage is data, under **GameConfig.asset > Content > Stage** and **Arenas**. The starting layout is in `DefaultContent.cs`.

- **Ground:** the floor as a line of points. Two points at the same X make a step, and `ZMin` and `ZMax` make the path narrower or wider. There is a floor everywhere, so nobody can fall out of the level.
- **Blocks:** things to walk around, jump on or break. A different `Top0` and `Top1` make a ramp. `Hits` makes it breakable.
- **Surfaces and Pads:** glue, wet paint, the fan and the springy erasers.
- **Arenas:** where each fight is, its waves, and the markers and paper planes that come with it.

Layouts are checked when the game starts: a step too high to jump, a gap or a missing enemy is reported instead of trapping players.

After changing `DefaultContent.cs`, run **Pencil Case > Reset Rules To Defaults** to copy it into GameConfig. That replaces any rule changes made in the Inspector.

## Code

```
Assets/_Project/Scripts/Sim     all game rules, plain C#, no Unity
Assets/_Project/Scripts/Game    input, drawing, HUD, sound
Assets/_Project/Scripts/Editor  the setup command
```

Input goes into `GameSim.Tick`, 60 times a second, and the views draw the result. `CancelRules.cs` holds the whole "never stuck in an animation" rule.

Run the rule tests without opening Unity:

```bash
dotnet test Tools/SimTests
```

## Art and animation

Each character is one drawing with joints, described by a rig in `Assets/_Project/Config/Rigs`. The view bends the drawing from the game state, so animation never delays a cancel.

- **New drawing:** change `texture` on the rig, then move its joints to match. Changes to joints and limbs apply the next time you press Play. The `sprite` on a hero is only its portrait.
- **Attack moves:** each hero has an `attackStyle` on its rig: claws, horn, tail or bump. `AttackMoves.cs` lists a different move for every attack as a few poses. Timing and reach still come from GameConfig.
- **Parts:** tails, wings, legs and claws are separate pictures, listed under `parts` on the rig from back to front, so nothing tears when they move. `Tools/Art/cut_parts.py` cuts them out of the drawings in `Art/Heroes` and draws the missing outline back onto the body (needs Python 3 with numpy and Pillow). If you change where the cuts or joints are, run it and then **Pencil Case > Reset Hero Rigs To Defaults**:

```bash
python3 Tools/Art/cut_parts.py
```

- **Enemies:** the same, with `Tools/Art/cut_enemies.py`, the drawings in `Art/Enemies` and **Pencil Case > Reset Enemy Rigs To Defaults**. Their attack poses are in `EnemyMoves.cs`.
- **Stage pictures:** `Art/Stage` has a backdrop per zone (`Back*`) and a floor and front edge per surface (`Floor*`, `Front*`), and `Art/Props` everything that stands on them. Replace any picture with your own under the same name. `Tools/Art/draw_stage.py` draws them all again, so take a picture out of its list first if you replaced it.
- **Tails and arms:** a part with a `line` bends along it and stretches only in length, so a paw or flame never changes size.
- **Sprite sheets or 3D models:** make a prefab with a component that extends `FighterView` and set it as `viewPrefab`.
- **Pose sheets:** run the `PoseSheets` play mode test with the `PCF_SHOTS` environment variable set to a folder. It draws every character in every pose. `AttackFilms` saves every hero's attacks and movements tick by tick, which is where ugly in-between frames show up.

## Sound and music

Everything in `Assets/_Project/Audio` is original and made by code, so there are no licences to track.

- **Your own sound or tune:** drop the file in and put it in its slot under **GameConfig > Sound**. Several clips in one slot are picked at random.
- **A hero's Ultimate theme:** set `ultimateMusic` on the hero. The blast comes 0.67 seconds in.
- **Change a generated one:** edit its script in `Tools/Audio` and run it (needs Python 3 and numpy). `generate_music.py` makes the title and fight tunes, `generate_boss_victory.py` the boss and victory tunes with the same instruments, `generate_ultimates.py` each hero's Ultimate theme, and `make_sfx.py` the sounds:

```bash
python3 Tools/Audio/generate_boss_victory.py
```

```bash
python3 Tools/Audio/make_sfx.py HitLight1 Ko
```

- **A new sound:** add it at the end of `Cue`, put a WAV with the same name in `Audio/Sfx`, give it a volume in `SoundDefaults.cs`, play it from `SoundView`, and run **Pencil Case > Set Up Project**.
- **Hear a whole run:** the `TwoPlayersCanFightThroughTheWholeStage` play mode test saves a recording when `PCF_SOUND` is set to a folder.

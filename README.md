# Pencil Case Fight

A kid-friendly couch co-op belt-scroller for 1 to 4 players. Villains keep stealing things; four sketchbook heroes go and get them back.

1. **The Great Desk Escape:** across the classroom, from the desk to the art table, after Scribble Cat and the pencil case.
2. **Hall Pass Havoc:** out of the door and down the hallway, from the chalkboard to the trophy case, after the Hall Monitor and the golden hall pass.
3. **Food Fight Frenzy:** through the school cafeteria at lunchtime, from the lunchboxes to the mystery meat counter, after King Mega-Melt and the golden spork.

- **Engine:** Unity 6000.3.31f1 (6.3 LTS), 3D URP, Input System
- **Release order:** Mac prototype, then Steam, then Xbox (GDK). There is no Xbox code yet.

## Play

1. Open this folder from Unity Hub with **6000.3.31f1**.
2. Open **Pencil Case > Open Game Scene** and press **Play**.
3. Press **A** on an Xbox pad, or **Space** on the keyboard.
4. Everyone joins and chooses a hero. When all are ready, press the same button once more.
5. The opening scene plays, and then level 1 begins. Hold the same button for a second and a half to skip the scene.
6. After every level the map of the school opens. The heroes already stand at the next place, so one more press goes on. Or walk back and play a level again.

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
| Choose: look / select / back | Stick / A / B | WASD / Space / H | Arrows / . / M |
| How to Play (on the title screen) | Y | Tab | |
| Pause (tap) / leave (hold 2 s) | Menu | Tab | Enter |

- **Dodge or Block:** with a direction held it dodges, without one it blocks.
- **Attack:** always goes the way you are facing. You stay put unless you also push forward.
- **Launcher / sweep:** flick up or down, then Attack. In the air, flick down and Attack to dive.
- **Dash-Attack:** Attack during a dodge.
- **Ultimate:** needs a full blue bar and an enemy on screen. Pressed before the bar is full, nothing happens except that the bar shakes.
- **Joining:** before the run on the select screen, or at any moment during it.
- **One of each:** two players can never be the same hero. Choosing and swapping skip the heroes that are taken, so with four players there is nobody to swap to. More about that in [docs/IDEAS.md](docs/IDEAS.md).
- **Back to the title:** choose **Exit** from the pause menu, or the last player holds Menu, Tab or Enter.
- **The map:** everybody moves the same heroes and everybody may pick. B calls a pick off for a moment, and before that it leads to choosing heroes again and back. Places under a scribble are still closed. What has been won is kept until the game goes back to the title.
- **Meatballs:** hit one in the air and it flies back at whoever threw it. The big glowing ones even knock the king dizzy.
- **Revive:** stand next to a teammate who is down.
- **Big enemies:** they shrug off hits and swing right through them. Block or dodge first, then hit them while they are tired.

**F1** shows the real hit boxes and state. **F2** switches between the level and a training room. **F3** jumps to the next level while somebody is playing, and from the last one back to the first; everybody keeps their seat and hero.

## Tune

Everything is in `Assets/_Project/Config` and can be changed while playing.

- **Hero_*.asset:** the four sliders for each hero. These are the only gameplay differences between heroes.
- **GameConfig.asset > Sound:** overall sound and music volume, and the clips and volume of every sound.
- **GameConfig.asset > Content:** shared health, move timings, enemies, waves, and `WaveMultiplier` for 1 to 4 players.
- **How enemies take hits** (Content > Enemies): `Stubborn` swings through everything until it is tired, `TiredTicks` is how long that opening lasts, and `CommitFrom` on a move is the moment light hits stop interrupting it.

### The levels

All levels are data, under **GameConfig.asset > Content > Levels**. Winning one opens the next on the map, and each one (a `LevelDef`) has a name, its place on the map and what has to be done there, what the scores say when it is won, a **Stage** and its **Arenas**. The starting layouts are in `DefaultContent.cs`, `DefaultHallway.cs` and `DefaultCafeteria.cs`.

- **Ground:** the floor as a line of points. Two points at the same X make a step, and `ZMin` and `ZMax` make the path narrower or wider. There is a floor everywhere, so nobody can fall out of the level.
- **Blocks:** things to walk around, jump on or break. A different `Top0` and `Top1` make a ramp. `Hits` makes it breakable.
- **Surfaces and Pads:** glue, wet paint, water, milk, and the springy erasers and jello.
- **Fans:** a fan stands behind the path and pushes heroes and enemies who are in front of it. `Reach`, `Mouth` and `Spread` are the length of its wind and half its width at both ends. **F1** shows it. How hard and how often it blows is `FanPush` and `FanCycle` under Tuning. With the `Kind` Magnet it is a magnet on the wall that looks straight at the player: `Force` above 0 pushes, below 0 pulls, and `Late` lets two of them take turns. Its shimmer starts 40 ticks before each gust. Two kinds lie in the path itself: **Steam** is a vent that lifts whoever jumps into it (`SteamLift`, `SteamRise`) and nudges walkers aside, and **Conveyor** is a belt as long as `Reach` that carries everybody on it to the left (`BeltSpeed`).
- **What can be hit back:** a hazard with a `Back` hit flies back to its thrower when a hero hits it, and `BackStun` makes captains and bosses dizzy. How fast it returns and what it is worth are `BackSpeed` and `BackMeter` under Tuning.
- **Arenas:** where each fight is, its waves, and what rolls, slides or flies through it. The last one is against the boss.

Layouts are checked when the game starts: a step too high to jump, a gap or a missing enemy is reported instead of trapping players.

After changing one of these files, run **Pencil Case > Reset Rules To Defaults** to copy it into GameConfig. That replaces any rule changes made in the Inspector.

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
- **Select screen:** `Tools/Art/draw_picker.py` draws everything on it with the crayon from `crayon.py`: panels, stars, arrows and words (needs Python 3 with numpy and Pillow). The stars of a hero come from its sliders.
- **Bars and cards:** `Tools/Art/draw_hud.py` does the same for the start card, the players' cards and bars, and the pause cards.
- **Lettering:** `Fonts/PencilCaseCrayon.ttf` is the game's own alphabet in the style of the logo, made by `draw_picker.py`, so there is no licence to track. It has capitals, digits and common punctuation. Anything else, such as accents, falls back to a system font until you add it to `LETTERS` in `crayon.py`.
- **Parts:** tails, wings, legs and claws are separate pictures, listed under `parts` on the rig from back to front, so nothing tears when they move. `Tools/Art/cut_parts.py` cuts them out of the drawings in `Art/Heroes` and draws the missing outline back onto the body (needs Python 3 with numpy and Pillow). If you change where the cuts or joints are, run it and then **Pencil Case > Reset Hero Rigs To Defaults**:

```bash
python3 Tools/Art/cut_parts.py
```

- **Enemies:** the same, with `Tools/Art/cut_enemies.py` (name the characters you want, such as `cut_enemies.py TaterTot`), the drawings in `Art/Enemies` and **Pencil Case > Reset Enemy Rigs To Defaults**. Their attack poses are in `EnemyMoves.cs`.
- **Effects and boss names:** `Tools/Art/draw_effects.py` draws the whistle ring, the crayon stroke, the shimmer of the magnets and the chalk dust, and for the cafeteria the sizzling ring, steam, frost and flames. `Tools/Art/letter_boss_frame.py` letters the name on each boss's health bar (`bossFrame` in the look of an enemy).
- **Paper rim:** every character gets its white cut-out edge and its shadow from its own drawing, in `Edge.shader`. A new drawing needs nothing extra.
- **Tails and arms:** a part with a `line` bends along it and stretches only in length, so a paw or flame never changes size.
- **Sprite sheets or 3D models:** make a prefab with a component that extends `FighterView` and set it as `viewPrefab`.
- **Pose sheets:** run the `PoseSheets` play mode test with the `PCF_SHOTS` environment variable set to a folder. It draws every character in every pose. `AttackFilms` saves the attacks and movements of every hero and every enemy tick by tick, which is where ugly in-between frames show up.

- **The score screen:** `Tools/Art/results_art.py` draws LEVEL 1 to LEVEL 3, CLEAR!, the ruler, the cards and the heroes as stickers with the same crayon (needs Python 3 with numpy and Pillow). Run it after changing a drawing in `Art/Heroes`. What each title is given for is in `Mvp.cs`, and the `ResultsPictures` play mode test takes a picture for every number of players:

```bash
python3 Tools/Art/results_art.py
```

### The map between two levels

A child's drawing of the school on a photographed desk. What the buttons do is in `GameSim.cs` under *The map between two levels*, and `MapView.cs` draws it. How long the news and the pick take is `MapOpenTicks` and `MapGoTicks` under Tuning.

- **The desk:** `Tools/Art/map/desk.py` photographs it in Blender, along with the crayon that colours places in. It needs the scans of `fetch_materials.py`.
- **The drawings:** `Tools/Art/draw_map.py` draws on that photograph, and everything that lies on it: the card, the path, the treasures and the bosses. Every place is drawn twice from the same shapes, in pencil and in crayon. Name the parts you changed, such as `draw_map.py sheet`.
- **The photographs** on the card are the first thing one sees of each level, and they grow until they are the level. After changing the beginning of a level, run the `MapPhotos` play mode test with `PCF_MAP` set to the full path of `Assets/_Project/Art/Map`.
- **A new level** needs `Place`, `Goal`, `MapX` and `MapY` in its `LevelDef`, a drawing in `draw_map.py` at the same spot, its treasure, its boss and its photograph. Then run **Pencil Case > Set Up Project**. Three levels fit on one screen. Every further one stands 525 to the right of the one before and makes the sheet that much longer: raise `MORE` in `desk.py` and in `draw_map.py` by 525 and run both. Where the next level will be stands a COMING SOON sign that nobody can enter or pass. It moves on by itself when a level is added; once all levels are there, take `sign` out of **Art > Map** and lower `MORE` by 525. The view goes along with the heroes by itself, and the Wizard's tower is always at the end. Without pictures a level still works, only its place stays empty.
- **See it:** the `MapPictures` play mode test takes a picture of everything that can happen on it when `PCF_SHOTS` is set to a folder.

```bash
python3 Tools/Art/draw_map.py
```

### The school

The world is a miniature 3D school, and only the characters are flat. Everything is under **GameConfig.asset > Art > Diorama**, and the files are in `Assets/_Project/Art/Diorama`.

- **Levels:** each level is built in Blender out of real things at one scale (1 unit is 5 cm), lit by one sun through a row of windows, and then photographed piece by piece from where the game's camera is. The game shows those photographs on simple models, so its light is already in the pictures. Only the shadows of whoever moves are added while playing.
- **Scale:** the heroes are paper figures 10 cm tall in a real world, so everything has its real size. The sizes are in `SIZES` in `Tools/Art/diorama/real.py`, and `level.py --sizes` measures the models. Big things run off the screen, and an obstacle is a real thing of the size that is needed, never a big thing made small. **Read [docs/level_design.md](docs/level_design.md) before adding anything to a level.**
- **Backdrops:** one wide picture per zone for the wall behind everything. `wallAway` is how far behind the path each one stands.
- **Treasure:** what the boss of a level stole, how big it is, and where he runs past with it (`cameoAt`). With a part called `Lid` it waits under that, until the boss is beaten.
- **Props:** the chalk, the marker, the blades of the fan, the tennis ball, the apple and the meatball. They roll, spin and bounce, so they are lit while the game runs.
- **Light:** the sun and the shade for the characters are sliders in the same place. The lens and its focus are in `Settings/Film.asset`.

What stands where:

- **Obstacles** come from the rules in `GameConfig.asset`. After moving one, run **Pencil Case > Export Level For Blender** and take new photographs. Until then the game stretches the old one to its new place, but its shadow stays behind.
- **Things that only decorate** are listed in `sets()` in `Tools/Art/diorama/level.py`. The models are in the `things_*.py` files next to it.
- **The hallway** has one file per zone, `hall_*.py`, with everything in it: its floor, what decorates it, its obstacles and its far wall. `hallway.py` puts them together. **The cafeteria** works the same way, with `cafe_*.py` and `cafeteria.py`.

To take photographs you need Blender 5, and Python 3 with numpy and Pillow. Get the free (CC0) wood, cloth and plaster scans once:

```bash
python3 Tools/Art/diorama/fetch_materials.py
```

Then photograph everything (about half an hour), or name the parts or props you changed:

```bash
python3 Tools/Art/diorama/photograph.py
```

```bash
python3 Tools/Art/diorama/photograph.py Block10 SillB
```

For the hallway or the cafeteria (`--level 3`), with or without names:

```bash
python3 Tools/Art/diorama/photograph.py --level 2
```

Afterwards run **Pencil Case > Set Up Project**. `level.py` can also show a quick preview of any spot and find things that pass through each other; how is at the top of that file. The walls come from `backdrops_books.py`, `backdrops_room.py` for the hallway `backdrops_hall.py` and for the cafeteria `backdrops_cafe.py`.

To see every part of all levels without playing them, run the `StagePictures` play mode test with `PCF_SHOTS` set to a folder.

### The opening scene

A child draws the Scribble Wizard, the bell rings before he is coloured in, and lightning does the rest. The story is in [docs/opening_cutscene.md](docs/opening_cutscene.md).

- **What happens when:** `IntroView.cs`. Everything follows from one clock: who goes where is in `Direct`, who does what in the `Act` functions, the camera in `Moves`, sounds and sparks in `Script`. The rules only know how long it lasts (`IntroTicks`).
- **Its music** is written to the same clock, so a moment that moves has to move in `Tools/Audio/generate_intro.py` too.
- **Its pictures** are under **GameConfig.asset > Art > Intro** and in `Art/Intro`. The scripts in `Tools/Art/intro` make them: `strokes.py` the order in which lines appear, `shapes.py` the lightning and the shadows, `faces.py` the wizard's laugh and the gaps in the page, and `hand.py` the child's hand. In Blender, `sleeve.py` makes its sleeve and `pencil.py` the pencil. The child's picture around the heroes is in `Tools/Art/diorama/doodles.py`; run `drawings_walls.py` and then `photograph.py NotebookA` after changing it.
- **Watch it as a video:** run the `IntroFilm` play mode test with `PCF_FILM` set to a folder, then:

```bash
python3 Tools/Art/intro/film.py FOLDER intro.mp4
```

The hand is cut out of [a photograph by Neven Krcmarek](https://unsplash.com/photos/person-holding-brown-pencil-V4EOZj7g1gw), free to use in a game under the [Unsplash licence](https://unsplash.com/license).

## Sound and music

Almost everything in `Assets/_Project/Audio` is original and made by code. Only the children, the school bell, the cat and the pencil of the opening scene are recordings. They are all in the public domain (CC0), and [listed here](Tools/Audio/recordings/SOURCES.md).

- **Your own sound or tune:** drop the file in and put it in its slot under **GameConfig > Sound**. Several clips in one slot are picked at random.
- **A hero's Ultimate theme:** set `ultimateMusic` on the hero. The blast comes 0.67 seconds in.
- **Change a generated one:** edit its script in `Tools/Audio` and run it (needs Python 3 and numpy). `generate_music.py` makes the title and fight tunes, `generate_boss_victory.py` the boss and victory tunes with the same instruments, `generate_intro.py` the music of the opening scene, `generate_ultimates.py` each hero's Ultimate theme, `recorded.py` the sounds cut from recordings, and `make_sfx.py` all the others:

```bash
python3 Tools/Audio/generate_boss_victory.py
```

```bash
python3 Tools/Audio/make_sfx.py HitLight1 Ko
```

- **A new sound:** add it at the end of `Cue`, put a WAV with the same name in `Audio/Sfx`, give it a volume in `SoundDefaults.cs`, play it from `SoundView`, and run **Pencil Case > Set Up Project**.
- **Hear a whole run:** the `TwoPlayersCanFightThroughTheWholeStage` play mode test saves a recording when `PCF_SOUND` is set to a folder.

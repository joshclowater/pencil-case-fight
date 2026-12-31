# Level 2 Design: The Hallway & Lockers — "Hall Pass Havoc"

> [!NOTE]
> **Design-only proposal (no code changes yet).** Every zone, elevation step, hazard, and enemy mechanic is mapped onto the **existing `Sim` primitives on `main`** (`Terrain` / `GroundPoint`, `BlockDef`, `SurfaceDef`, `FanDef`, `PadDef`, `HazardKind`, `ArenaDef`) and the **photographed miniature 3D classroom diorama + flat wax-crayon standee** art direction from PR #13.

---

## 1. Story Hook & Why This Is Level 2

Right after rescuing the Pencil Case on the teacher's desk in Level 1, the **Golden Hall Pass** gets swiped through the open classroom door! The four sketchbook heroes (**Sunflower Dragon, Unicorny, Potato, and Fire & Ice Kiwi**) scramble along the green chalkboard tray out into the school hallway, weaving through coat hooks, open metal lockers, a slippery water fountain floor, and up onto the Trophy Case Bench to confront **The Hall Monitor**.

**Why it works as Level 2:**
- **Natural spatial continuation:** Picks up literally one step outside the Level 1 classroom door.
- **Absorbs two iconic school spaces cleanly:** Both the **Chalkboard Tray** and **Inside the Open Lockers** fit naturally as distinct miniature diorama zones without forcing a vertical-only level.
- **Escalates Level 1's mechanics:** Starts at Level 1's mid-game intensity (`Med` → `BOSS`), introduces narrow-belt lane discipline right away (Zone 1 `Z = 3.2`), adds **push & pull magnet beams** (reusing `FanDef`), introduces two fresh hallway regular enemies (**Detention Slip Swooper** and **Locker Magnet-Imp**), and ramps up rolling-lane hazards (`HazardKind.Marker`) and expanding floor rings (`HazardKind.InkWave`).
- **Zero Pits Guarantee:** `Terrain.Floor(x, z)` always resolves to a single continuous walkable surface beneath every upper shelf, binder ramp, and yearbook stack.

---

## 2. Full Stage Elevation & Progression Blueprint

![Level 2 Side-Profile Elevation and Progression Blueprint](images/level_2/elevation_blueprint.png)

```mermaid
flowchart LR
    Z1["Zone 1: Chalkboard Tray<br/>(Y: 3.0, Narrow Z: 3.2)"]
    T1(["Yardstick Ramp DOWN<br/>Y: 3.0 to 1.4"])
    Z2["Zone 2: Coat Hooks & Corkboard<br/>(Y: 1.4 + Folder Ledge 2.7)"]
    T2(["Backpack & Crate Climb UP<br/>Y: 1.4 to 2.4 to 3.4"])
    Z3["Zone 3: Open Locker Shelf Row<br/>(Y: 3.4 + Top Shelf 4.6, Magnets)"]
    T3(["Red 3-Ring Binder Slide DOWN<br/>Y: 3.4 to 0.0"])
    Z4["Zone 4: Water Fountain & Floor<br/>(Y: 0.0 Linoleum + Basin Ledge 1.3)"]
    T4(["Oak Bench Stairs UP<br/>Y: 0.0 to 1.0 to 2.0"])
    Z5["Zone 5: Trophy Case Bench<br/>(Y: 2.0 + Yearbook Stacks 3.3)"]

    Z1 --> T1 --> Z2 --> T2 --> Z3 --> T3 --> Z4 --> T4 --> Z5
```

---

## 3. Zone-by-Zone Breakdown (5 Miniature Diorama Zones)

### Zone 1: Chalkboard Tray (`X = 0–30`, `Y = 3.0 → 1.4`, Narrow Belt `Z = 1.1..4.3`)

![Level 2 Zone 1 Diorama Concept: The Chalkboard Tray](images/level_2/zone1_chalkboard_tray.jpg)

* **Diorama Look & Atmosphere:** A real brushed-aluminum / oak chalkboard chalk rail running along a dusty dark-green slate chalkboard wall (faint white chalk doodles in soft bokeh) leading straight toward a glowing miniature classroom doorway on the right.
* **Geometry & Belt Depth:** Tight, punchy **`Z` width of `3.2` units** (`ZMin = 1.1, ZMax = 4.3`)—immediately feels different from Level 1's wide desk and rewards crisp jumping and lateral spacing.
* **Obstacles & Hazards:**
  * **Sweeping Felt Chalkboard Eraser** *(reuses `HazardKind.Marker` with wider X-footprint & white chalk-dust puff VFX)*: Periodically slides left across the narrow tray along a telegraphed lane—single-jump cleanly over it while brawling.
  * **Stubby White Chalk Sticks** *(low `BlockDef`, `H = 0.6u`)*: Small jumpable speed-bumps scattered along the rail.
* **Encounter (`E1` — Chalk Rail Run, `X ≈ 15`):**
  * W1: 4 Scribble Grunts + 2 Paper-Ball Hoppers with two timed **Sweeping Felt Eraser** passes.
  * *Reward:* Breakable **Chalk Box** at `X = 25` drops **Heart #1** right before the exit ramp.
* **Transition Down to Zone 2:** A tilted wooden **yardstick ramp** (`X = 26–33`) slopes smoothly out the doorway and down (`Y = 3.0 → 1.4`) onto the hallway coat-cubby bench.

---

### Zone 2: Coat Hooks & Corkboard (`X = 30–64`, `Y = 1.4 → 3.4`, Back Ledge `Y = 2.7`)

![Level 2 Zone 2 Diorama Concept: Coat Hooks and Corkboard](images/level_2/zone2_coat_hooks.jpg)

* **Diorama Look & Atmosphere:** Warm sunlit oak hallway cubby bench backed by real brushed-metal coat hooks holding colorful miniature canvas backpacks, dangling wooden `"HALL PASS"` tags, and a softly blurred brown corkboard wall pinned with school flyers and colored pushpins.
* **Geometry & Changing Belt Depth:**
  * Widens back out (`Z = 0..5.6`) with a raised **Manila Folder Stack Ledge (`Y = 2.7`)** along the back lane (`X = 40–52`), accessed via a tilted clipboard ramp or single jump.
  * At `X = 52–57`, two oversized **Hanging Backpack Walls** pinch the aisle down to `Z = 3.6` for a tight choke-point brawl.
* **Obstacles & Navigation:**
  * **Pushpin Row Barricades** *(low `BlockDef`, `H = 0.85u`)*: Giant colorful plastic pushpins standing in a line—single-jump over or launch enemies across.
  * **Dangling Hall-Pass Tags** and **Breakable Folder Stacks** hiding meter sparkles.
* **Encounters (`E2` & `E3`):**
  * **E2 (Coat Hook Ambush, `X ≈ 45`):** 3 Grunts + 2 Chalk Tossers perched on the Folder Stack Ledge + 2 **Detention Slip Swoopers** fluttering in from the corkboard.
  * **E3 (Hall Pass Choke, `X ≈ 55`):** 1 Scribble Brute + 2 Grunts + 2 **Detention Slip Swoopers** + 1 Eraser-Skater Dasher in the pinched backpack aisle. Drops **Heart #2** on completion.
* **Transition Up to Zone 3:** A two-step **Backpack & Storage Crate Climb (`Y = 1.4 → 2.4 → 3.4`)** (`X = 58–65.5`) lifts the party right into the row of open metal lockers.

---

### Zone 3: Open Locker Shelf Row (`X = 64–104`, `Y = 3.4`, Top Shelf `Y = 4.6`, Exit Slide `→ 0.0`)

![Level 2 Zone 3 Diorama Concept: Open Locker Shelf Row with The Locker Troll](images/level_2/zone3_locker_shelves.jpg)

* **Diorama Look & Atmosphere:** Inside a row of real painted slate-blue metal school lockers with doors swung open—stacked colorful 3-ring binders (red, yellow, green), stamped louvered metal shelves, shiny red horseshoe magnets stuck to the metal wall, and a real magnetic **locker mirror** reflecting soft hallway light in the blurred background.
* **Geometry & Verticality:**
  * Continuous safe **lower metal locker floor (`Y = 3.4`)**.
  * Elevated **Top Locker Metal Shelf (`Y = 4.6`, `X = 74–93`)** accessible via a **Pink Eraser Bounce Pad** (`X = 70.5`) and twin tilted 3-ring binder ramps.
* **Signature Mechanic — Locker Magnets (`FanDef` Push & Pull):**
  * Mounted along the metal back wall at `X = 72` (**Pull Magnet**, negative force gently tugging fighters toward the back wall/shelf) and `X = 91` (**Push Magnet**, positive force pushing fighters forward).
  * Reuses `FanDef` directly (signed `Force`)—pulses in clear rhythmic bursts with a concentric metallic shimmer telegraph, never deals damage, and pushes/pulls enemies too.
* **Encounter (`E4` — Level 2 Mid-Boss: The Locker Troll, `X ≈ 86`):**
  * **Wave 1:** 2 **Locker Magnet-Imps** + 2 Chalk Tossers on the Top Locker Shelf.
  * **Wave 2:** **The Locker Troll** (stuffed gym-bag Captain) patrols the lower locker floor while 2 **Locker Magnet-Imps** and 2 Tossers back him up—players use the Bounce Pad & Magnet bursts to flank between shelves. Drops **Heart #3** before the exit slide.
* **Transition Down to Zone 4:** A giant **tilted red 3-ring binder ramp** (`X = 98–107`) slides the heroes dramatically down (`Y = 3.4 → 0.0`) out of the lockers onto the hallway linoleum floor.

---

### Zone 4: Water Fountain & Hallway Floor (`X = 104–140`, `Y = 0.0`, Fountain Ledge `Y = 1.3`)

![Level 2 Zone 4 Diorama Concept: Binder Ramp into Water Fountain and Hallway Linoleum](images/level_2/zone4_water_fountain.jpg)

* **Diorama Look & Atmosphere:** Bright, wide **glossy speckled cream-and-teal school hallway linoleum** beneath a real brushed stainless-steel wall-mounted drinking fountain and a row of closed blue lockers receding in soft bokeh.
* **Geometry & Verticality:**
  * Wide open hallway floor (`Y = 0.0`, `Z = 0..6.0`) with a **Stainless Fountain Basin Ledge (`Y = 1.3`, `X = 118–129`)** along the back wall reached by a **Bounce Pad** (`X = 115.5`) or single jump.
* **Obstacles & Rolling Lane Hazards:**
  * **Reflective Wet Water Puddle** *(reuses `SurfaceKind.Paint` slippery physics)*: Shimmering clear puddle right beneath the drinking fountain—heroes and enemies alike slide playfully across it.
  * **Rolling Canvas Sneaker & Tumbling Backpack Hazards** *(reuses `HazardKind.Marker` with `HazardCue` lane telegraphs)*: Loose gym sneakers and a tumbling backpack roll right-to-left down telegraphed `Z`-lanes—jump over them or hop onto the Fountain Ledge.
  * **Wet-Floor Caution Cone** *(solid walk-around/double-jump `BlockDef`)*: Great cover for bonking Eraser-Skater Dashers dizzy.
* **Encounters (`E5` & `E6` — Peak Pre-Boss Gauntlet):**
  * **E5 (Fountain Slip-Up, `X ≈ 118`):** 2 Eraser-Skater Dashers + 2 **Locker Magnet-Imps** + 2 Chalk Tossers on the Fountain Ledge.
  * **E6 (Sneaker Stampede, `X ≈ 131`):** 2 Scribble Brutes + 2 **Detention Slip Swoopers** + 2 Dashers while periodic **Rolling Sneakers** zip across alternating `Z`-lanes. Breakable **Lunch Bag** drops **Heart #4** before the Trophy Bench stairs.
* **Transition Up to Zone 5:** Two broad wooden **Hallway Bench Steps (`Y = 0.0 → 1.0 → 2.0`)** (`X = 136–142`) lead up onto the grand Trophy Case Bench.

---

### Zone 5: Trophy Case Bench (`X = 140–170`, `Y = 2.0`, Flanking Yearbooks `Y = 3.3`)

![Level 2 Zone 5 Diorama Concept: Trophy Case Bench Boss Arena with The Hall Monitor](images/level_2/zone5_trophy_bench.jpg)

* **Diorama Look & Atmosphere:** A wide polished warm-oak hallway bench acting as the Boss Stage, framed by a real illuminated wood-and-glass **School Trophy Case** softly blurred behind it—gleaming with brass trophies, blue ribbons, and team photos. Sitting proudly on a red velvet cushion in the center-back is the stolen **Golden Hall Pass**.
* **Geometry & Arena Toys:**
  * Wide flat arena (`Width = 18`, `Depth = 6.0`, `Y = 2.0`).
  * **Two Flanking Yearbook & Detention-Slip Stacks (`Y = 3.3`)** on the far left and right edges—act as sturdy bumpers for baiting **The Hall Monitor's Clipboard Charge** into an extended Dizzy/Tired stun.
  * **Two Late Bounce Pads (`PadDef.Late = true`)** pop up in the foreground at 50% Boss HP so players can vault cleanly over double Whistle Soundwaves.
* **Encounter (`E7` — Level 2 Boss: The Hall Monitor, `X ≈ 156`):**
  * **Phase 1 (100%–50% HP):** Alternates **Clipboard Charge** (reuses `BossCharge`—bait into the flanking Yearbook Stacks to dizzy) and **Whistle Slam** (short-range slam + spawns 2 **Detention Slip Swoopers** / Grunts periodically for Ultimate meter).
  * **Phase 2 (50%–0% HP — "DETENTION ENRAGE"):**
    * Drops **Heart #5** onto a flanking Yearbook Stack and pops up both **Pink Eraser Bounce Pads**.
    * **Whistle Soundwave (`HazardKind.InkWave`):** Blows a sharp silver whistle that unleashes a bright golden-orange expanding crayon soundwave ring across the bench—single-jump over it or bounce onto the Yearbook Stacks and punish with an aerial **Dive**.
    * **Detention Slip Barrage:** Sends 1–2 gliding pink detention slips (`HazardKind.PaperPlane`) across the arena during Phase 2.
  * **Victory:** Defeating The Hall Monitor sends his clipboard and orange sash fluttering off into harmless confetti, the **Golden Hall Pass** drops onto the bench, and the four heroes celebrate.

---

## 4. New Level 2 Bad Guys & Bosses (Wax-Crayon Art Gallery)

All four new Level 2 enemies match the **simplified chunky dark-grey wax-crayon on pure white** style established with the four heroes and Level 1 bad guys:

### New Regular Enemy #1: Detention Slip Swooper (`Zone 2+`)
![Detention Slip Swooper — New Regular Enemy](images/level_2/enemy_detention_slip_swooper.jpg)

| Attribute | Spec |
|---|---|
| **Base HP (1P)** | `35 HP` *(lightweight aerial harasser)* |
| **Visual Silhouette** | Grumpy folded pastel-pink detention slip with tiny paper wings, slanted angry crayon brows, and dangling stubby feet |
| **Behavior & Counterplay** | Hovers at mid-air height (`Y ≈ 1.1u`) and swoops diagonally down at heroes before fluttering back up. **Counter:** Single-jump into `Air1–3` combos or swat out of mid-air with `Launcher`! |

### New Regular Enemy #2: Locker Magnet-Imp (`Zone 3+`)
![Locker Magnet-Imp — New Regular Enemy](images/level_2/enemy_locker_magnet_imp.jpg)

| Attribute | Spec |
|---|---|
| **Base HP (1P)** | `60 HP` *(sturdy hallway bruiser)* |
| **Visual Silhouette** | Chunky bright-red U-shaped horseshoe magnet with flat silver-grey tips acting as stompy feet, mischievous smirk, and stubby crayon arms |
| **Behavior & Counterplay** | Stomps toward players and does a telegraphed **Mini-Magnet Tug** (short-range pull pulse) before a headbutt slam! **Counter:** Dodge-roll out of the tug ring or punish during its brief recovery pause. |

### Mid-Boss (Zone 3): The Locker Troll — *Stuffed Gym-Bag Captain*
![The Locker Troll — Level 2 Mid-Boss](images/level_2/boss_locker_troll.jpg)

| Attribute | Spec |
|---|---|
| **Sim Archetype** | Upgraded `EnemyKind.Captain` (or `EnemyKind.LockerTroll`) |
| **Base HP (1P)** | `320 HP` *(step up from Level 1's 280 HP Captain)* |
| **Visual Silhouette** | Overstuffed dark-teal/navy gym drawstring bag, jagged zipper grin, crooked red sneaker poking out the top, swinging a tied yellow gym sock club |
| **Moveset** | 1) **Gym-Bag Slam (`CaptainSlam`, `Heavy = true`)**: Armored overhead smash with a brief dizzy recovery window. <br/>2) **Sock Sweep (`CaptainSweep`)**: Wide horizontal sweep across the locker shelf (jumpable or blockable). |
| **Arena Synergy** | Fights between the **Pull & Push Locker Magnets** (`X = 72` & `91`) while 2 Chalk Tossers snipe from the Top Metal Shelf (`Y = 4.6`). |

### Final Boss (Zone 5): The Hall Monitor — *Whistle & Clipboard Enforcer*
![The Hall Monitor — Level 2 Final Boss](images/level_2/boss_hall_monitor.jpg)

| Attribute | Spec |
|---|---|
| **Sim Archetype** | Upgraded `EnemyKind.Boss` (or `EnemyKind.HallMonitor`) |
| **Base HP (1P)** | `800 HP` *(step up from Level 1's 720 HP Boss)* |
| **Visual Silhouette** | Stern dark-indigo/charcoal scribble enforcer wearing a bright neon-orange diagonal safety sash with a yellow star badge, silver whistle, and tan wooden clipboard |
| **Moveset** | 1) **Clipboard Charge (`BossCharge`, `Heavy = true`)**: Rockets across the bench behind his clipboard; baiting him into the flanking Yearbook Stacks triggers a bonus dizzy stun. <br/>2) **Whistle Blast (`BossInkSlam` → `HazardKind.InkWave`)**: Blows his whistle to send a bright golden-orange expanding jumpable soundwave ring across the bench (double-pulse in Phase 2). <br/>3) **Detention Slip Toss (Phase 2)**: Launches 1–2 gliding pink detention slips (`HazardKind.PaperPlane`) while summoning 2 Swoopers/Grunts. |

---

## 5. Difficulty Curve & Pacing Schedule (1–4 Players)

| # | Zone & X | Encounter Name | Base 1P Composition | `ExtraAttackers` | Terrain / Hazard Twist |
|---|---|---|---|---|---|
| **E1** | Z1 (`X = 15`) | Chalk Rail Run | W1: 4 Grunts + 2 Hoppers | `0` | Narrow `Z = 3.2` chalk tray + 2 **Sweeping Felt Eraser** passes (`Marker`) |
| **E2** | Z2 (`X = 45`) | Coat Hook Ambush | W1: 3 Grunts + 2 Tossers + 2 **Swoopers** | `0` | Elevated Folder Ledge (`Y = 2.7`) + Pushpin barriers |
| **E3** | Z2 (`X = 55`) | Hall Pass Choke | W1: 1 Brute + 2 Grunts + 2 **Swoopers** + 1 Dasher | `+1` | Narrow `Z = 3.6` hanging-backpack choke point; drops **Heart #2** |
| **E4** | Z3 (`X = 86`) | **Mid-Boss: Locker Troll** | W1: 2 **Magnet-Imps** + 2 Tossers · W2: **Locker Troll** + 2 **Magnet-Imps** + 2 Tossers | `+1` | Split `Y = 3.4 / 4.6` metal shelves + **Magnet Pull/Push (`FanDef`)** + Bounce Pad; drops **Heart #3** |
| **E5** | Z4 (`X = 118`) | Fountain Slip-Up | W1: 2 Dashers + 2 **Magnet-Imps** + 2 Tossers | `+1` | Glossy wet puddle (`Paint` slip) + Fountain Ledge (`Y = 1.3`) + Caution Cone |
| **E6** | Z4 (`X = 131`) | Sneaker Stampede | W1: 2 Brutes + 2 **Swoopers** + 2 Dashers | `+1` | Periodic **Rolling Sneaker / Backpack** lanes (`Marker`); drops **Heart #4** |
| **E7** | Z5 (`X = 156`) | **Boss: Hall Monitor** | 2-Phase **Hall Monitor** + periodic **Swooper**/Grunt pairs | `+1` | Oak Bench (`Y = 2.0`) + Flanking Yearbooks (`Y = 3.3`) + Late Bounce Pads + **Whistle `InkWave`** + Detention `PaperPlane` |

---

## 6. Engine Mapping: Built Directly on Existing `Sim` Primitives

| Level 2 Feature | Existing `Sim` Primitive on `main` | Small Delta Needed (When Implementing) |
|---|---|---|
| **Chalkboard Tray narrow lane** | `GroundPoint.ZMin` / `ZMax` | Data only (`ZMin = 1.1, ZMax = 4.3`) |
| **Sweeping Felt Eraser & Rolling Sneaker** | `HazardKind.Marker` + `HazardCue` | Reuse `Marker` behavior; add visual skin per stage/zone |
| **Locker Magnets (Push & Pull)** | `FanDef` | Allow signed `Force` (`< 0` = pull toward magnet, `> 0` = push away) |
| **Water Fountain Wet Puddle** | `SurfaceKind.Paint` | Reuse `Paint` slip physics with clear glossy water decal |
| **Folder Ledge, Locker Shelves, Yearbooks** | `BlockDef` + `PadDef` | Add new `GroundKind` / `BlockKind` visual entries for Hallway props |
| **Detention Slip Swooper & Locker Magnet-Imp** | `EnemyKind` + `EnemyBrain` | Add 2 lightweight behaviors (hover-swoop & short-range pull-stomp) |
| **Locker Troll & Hall Monitor** | `EnemyKind.Captain` & `EnemyKind.Boss` (`BossInkSlam`, `BossCharge`, `InkWave`, `PaperPlane`) | Reuse Captain/Boss brains with Level 2 rigs, HP tuning, & golden Whistle `InkWave` tint |
| **Multi-Level Progression** | `GameContent.Stage` + `Arenas` | Wrap current stage + arenas into a `LevelDef[]` array (`Level 1: Classroom Desk`, `Level 2: Hall Pass Havoc`) |

# Breaking the Template: Making Levels 1, 2 & 3 Feel Distinct

## 1. Diagnosis: Why All 3 Levels Feel Identical Right Now

Auditing `DefaultContent.cs`, `DefaultHallway.cs`, and `DefaultCafeteria.cs` shows that even though the *art and props* look totally different, all three levels currently run the **exact same macro-blueprint**:

1. **Same 7-lock cadence:** Every level is `~170u` long with exactly **7 hard camera locks** (`Lock → Lock → Lock → Zone-3 Mid-Boss → Lock → Lock → Zone-5 Boss`).
2. **Same Zone-3 Mid-Boss template:** Captain Scribble, Locker Troll, and Baron Brainfreeze all live in Zone 3, share the same 2-move rhythm (`CaptainSlam` + `CaptainSweep`), and fight in front of an identical raised back shelf (`Y + 1.3`) with 2 ranged enemies above and 1 bounce pad on the left.
3. **Copy-pasted Boss Arena geometry:** All three Boss Arenas use identical coordinates:
   - **Level 1 (`LockX = 162`):** Two symmetric `Dictionary` stacks at `X ± 10, Z = 2.9..6.0, Y + 1.3` + two `Late = true` pads at `X ± 3, Z = 0.9`.
   - **Level 2 (`LockX = 156`):** Two symmetric `Yearbooks` stacks at `X ± 10, Z = 2.9..6.0, Y + 1.3` + two `Late = true` pads at `X ± 3, Z = 0.9`.
   - **Level 3 (`LockX = 160`):** Two symmetric `CounterTrays` stacks at `X ± 10, Z = 2.9..6.0, Y + 1.3` + two `Late = true` pads at `X ± 3, Z = 0.9`.
   - And all three bosses share the same *Slam → Charge-into-side-stack → 50% Angry Wave Ring* flow.

---

## 2. The Fix: Three Distinct Level Identities & Three Totally Different Boss Rooms

![3-Level Pacing Timelines and Boss Arena Floorplan Comparison](images/level_variety_overhaul/blueprint.png)

### Level 1 — "The Great Desk Escape" *(Classic Adventure · 5 Tight Locks)*
* **Role:** The clean, welcoming classic beat-'em-up that owns the traditional formula.
* **Key Tweaks:**
  * Trim from **7 locks down to 5 punchier locks** (merge *Cubby Ambush* + *Bin Choke* into one brisk 2-wave Zone 2 brawl, and fold *Textbook Terrace* into a quick rolling skirmish on the way up the ramp).
  * **Keep Captain Scribble as the ONLY classic Zone-3 Mid-Boss**, so encountering a solo mid-stage Captain feels special here instead of mandatory everywhere.
  * **Keep the Symmetrical Sketchbook + Flanking Dictionaries Boss Room**—Level 1 owns that classic wrestling-ring layout exclusively.

---

### Level 2 — "Hall Pass Havoc" *(High-Speed Hallway Chase · 4 Locks)*
* **Role:** Fast, breathless, horizontal **escape & ambush**—completely breaks Level 1's rhythm from second one.
* **4 Distinct Twists:**
  1. **Zone 1 (Chalkboard Tray) = Open-Scroll Running Skirmish (NO Lock):** Enemies and sweeping felt erasers stream across the narrow chalk rail *while the camera keeps rolling with the players* all the way out the doorway.
  2. **Zone 2 (Coat Hooks) = Smash the Backpack/Locker Barricade (Objective Lock):** Instead of "kill 8 enemies," a chunky **Stuffed Backpack Barricade** (`15 hits` with visual crack feedback) blocks the climb into the lockers while Swoopers & Grunts swarm you. Smash the barricade → encounter clears immediately and opens the lockers.

![POC 1 — Level 2 Zone 2: Smash the Stuffed Backpack Barricade](images/level_variety_overhaul/poc_1_l2_barricade.jpg)

  3. **Move the Mid-Boss to Zone 4 (Slippery Water Fountain Ambush):** Zone 3 (Open Lockers) becomes a quick, frantic **Magnet Push/Pull burst room** (no Mid-Boss), and **The Locker Troll** barges in during **Zone 4** right on top of the **slippery wet linoleum puddle** while tennis balls roll past—totally different terrain, footing, and timing than Level 1.
  4. **Brand-New Asymmetric Boss Arena (Zone 5 — Trophy Case Bench):**
     * **Delete the 2 flanking stacks and both bounce pads.**
     * Replace with **1 long Raised Center Trophy Podium** along the back wall (`X = 152..162, Z = 3.8..6.0`) with **twin ramps** on left and right, plus **2 Central Brass Trophy Pillars** standing in the middle of the lower bench (`Z = 1.6`).
     * **New Boss Feel:** **The Hall Monitor** starts *up on the Trophy Podium* blowing double **Whistle Waves** and tossing **Detention Slips**—forcing players to run up the ramps to knock him off his high horse onto the lower bench, then bait his **Clipboard Charge** into one of the **central Trophy Pillars** to bonk him dizzy.

![POC 2 — Level 2 Redesigned Boss Arena: Raised Trophy Podium + 2 Center Trophy Pillars](images/level_variety_overhaul/poc_2_l2_boss_podium.jpg)

---

### Level 3 — "Food Fight Frenzy" *(Interactive Food-Fight Toybox · 4 Locks)*
* **Role:** Playful, bouncy, high-chaos sandbox built around **Jello springs, conveyor movement, steam, and meatball batting**.
* **5 Distinct Twists:**
  1. **Zone 1 (Lunchbox Row) = Open-Scroll Obstacle Dash (NO Lock):** Hop over juice boxes, smash cracker packs, and swat stray Tater-Tots on the move straight onto the Cafeteria Table.
  2. **Zone 2 (Cafeteria Table) = Meatball Batting Gallery:** Position Spaghetti Slingers across a raised back tray shelf where batting their meatballs right back into them clears the wave twice as fast.
  3. **Zone 3 Mid-Boss Twist — Melt Baron Brainfreeze on the Steam Vents:** Put 2 active **Hot Steam Vents** right in the middle of the Serving Line; if players lure **Baron Brainfreeze** onto a puffing steam vent for ~0.6 s, he panics, **melts slightly, and drops straight into a long Dizzy stun**.

![POC 3 — Level 3 Zone 3: Melt-Stun Baron Brainfreeze Over a Hot Steam Vent](images/level_variety_overhaul/poc_3_l3_steam_melt.jpg)

  4. **Zone 4 (Dish Return) = One Continuous Scrolling Conveyor Run + Dish-Jam Barricade:** Replace the two static conveyor locks with a single breathless run *against* the moving belt while apples & meatballs fly down the track, ending when you smash the **Dish-Wash Tray Jam** blocking the stairs.
  5. **Brand-New Bouncy Boss Arena (Zone 5 — Mystery Meat Counter):**
     * **Delete both flanking tray stacks.**
     * Add a **live mini Conveyor Strip** along the back half of the counter (`Z = 3.6..6.0`) that slides trays, meatballs, and careless fighters across the room, paired with **3 permanent Jello-Cube Bounce Pads** arranged across the front (`Left`, `Front-Center`, `Right`) from the very start of the fight.
     * **New Boss Feel:** **King Mega-Melt** leans heavily into his **Baseball Batting Loop**—firing rapid meatball volleys + a glowing **Mega-Meatball** (and leaping Sizzle Waves). Players bounce between the 3 Jello cubes and smack Mega-Meatballs straight back into his bun to pop him dizzy—no side-stack bonk copy-paste.

![POC 4 — Level 3 Redesigned Boss Arena: Live Back Conveyor + 3-Jello Batting Ring](images/level_variety_overhaul/poc_4_l3_boss_conveyor.jpg)

---

## 3. Small `Sim` Engine Additions Required (~40 Lines Total)

Almost all of this is **level data** (`DefaultContent.cs`, `DefaultHallway.cs`, `DefaultCafeteria.cs`), plus **3 small, reusable `Sim` hooks**:

| New `Sim` Hook | Where | ~Lines | What It Unlocks |
|---|---|---|---|
| **1. `ArenaDef.NoLock` (Open-Scroll Skirmish)** | `StageDirector.cs` | ~12 lines | Spawns enemies & `HazardCue`s as `CameraX` crosses `LockX` *without* locking the camera—unlocks running escapes (L2 Z1, L3 Z1, L3 Z4). |
| **2. `ArenaDef.ObjectiveBlock` (Breakable Barricade)** | `StageDirector.cs` | ~15 lines | An arena clears the instant its tagged `BlockDef` (e.g. Backpack Barricade or Dish Jam) shatters, sending remaining helpers packing. |
| **3. `EnemyDef.SteamWeak` (Environmental Stun)** | `HazardRules.cs` / `EnemyBrain.cs` | ~10 lines | Standing on an active `FanKind.Steam` vent triggers `EnemyBrain.Stun` on **Baron Brainfreeze**. |

### Suggested Rollout Order
1. **Pass 1 (Biggest Immediate Impact — Boss Arenas & Pacing):** Redesign Level 2 & Level 3's Boss Arenas (Back Podium + Pillars; Back Conveyor + 3-Jello Batting Ring), move Locker Troll to Zone 4's wet floor, and trim redundant locks across all 3 levels.
2. **Pass 2 (Set-Piece Hooks):** Add `NoLock` open-scroll runs (Chalk Rail, Lunchbox Row, Conveyor Belt), `ObjectiveBlock` barricades (Backpack Barricade & Dish Jam), and Baron Brainfreeze's Steam-Vent melt stun.

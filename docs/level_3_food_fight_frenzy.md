# Level 3 Design: The Cafeteria — "Food Fight Frenzy"

> [!NOTE]
> **Design-only proposal (no code changes yet).** Calibrated to *Pencil Case Fight*'s photographed miniature 3D diorama + flat wax-crayon standee art style and mapped directly onto the `Sim` primitives on `main` (`Terrain` / `GroundPoint`, `BlockDef`, `SurfaceDef`, `FanDef`, `PadDef`, `HazardKind`, `ArenaDef`), with one joyful new combat toy: **battable meatballs**.

---

## 1. Story Hook & Why This Is Level 3

After blasting past the Hall Monitor in Level 2, the Unfinished Wizard's mischief spills straight through the swinging double doors of the **School Cafeteria**—turning lunchtime into a full-blown **Food Fight Frenzy**!

**Why it shines as Level 3:**
- **Huge visual & material contrast:** Cool brushed **stainless steel**, bright **red-and-white checkered food trays**, glossy **spilled milk**, translucent wobbling **Jello cubes**, and oversized 5 cm-scale cafeteria food pop dramatically after the warm wood & slate tones of Levels 1 and 2.
- **Natural home turf for Potato & Fire & Ice Kiwi:** Potato faces his crispy cafeteria cousins (**Tater-Tot Tumblers**), while Fire & Ice Kiwi feels right at home between the **hot steam vents** and **Baron Brainfreeze**!
- **Two unforgettable mechanical twists:**
  1. **Jello-Cube Bounce Pads** *(reuses `PadDef`)*: Translucent red and lime gelatin cubes that squish and boing heroes up onto checkered tray stacks and the glass sneeze guard.
  2. **Battable Meatballs** *(new deflection rule on `Hazard`)*: Lobbed by **Spaghetti Slingers** and **King Mega-Melt**—striking a meatball in mid-air with *any* Hero Attack bats it right back at high speed with a big yellow hit-star, dealing heavy damage, knockback, and bonus Ultimate meter to enemies (and stunning Bosses).
- **Zero Pits Guarantee:** Every upper tray stack, glass sneeze guard, and dish rack sits above a continuous walkable floor—zero bottomless gaps.

---

## 2. Full Stage Elevation & Progression Blueprint

![Level 3 Side-Profile Elevation and Progression Blueprint](images/level_3/elevation_blueprint.png)

```mermaid
flowchart LR
    Z1["Zone 1: Lunchbox Row<br/>(Y: 1.2, Bench + Juice Boxes)"]
    T1(["Checkered Tray Ramp UP<br/>Y: 1.2 to 2.2"])
    Z2["Zone 2: Cafeteria Table<br/>(Y: 2.2 + Tray Deck 3.4, Milk & Jello)"]
    T2(["Milk-Crate Stairs UP<br/>Y: 2.2 to 2.8 to 3.4"])
    Z3["Zone 3: Serving Line<br/>(Y: 3.4 + Glass Sneeze Guard 4.7, Steam)"]
    T3(["Steel Tray Chute DOWN<br/>Y: 3.4 to 0.8"])
    Z4["Zone 4: Dish-Return Conveyor Belt<br/>(Y: 0.8 Moving Belt + Dish Rack 2.0)"]
    T4(["Pastel Tray Stairs UP<br/>Y: 0.8 to 1.4 to 2.0"])
    Z5["Zone 5: Mystery Meat Counter<br/>(Y: 2.0 + Flanking Trays 3.3)"]

    Z1 --> T1 --> Z2 --> T2 --> Z3 --> T3 --> Z4 --> T4 --> Z5
```

---

## 3. Zone-by-Zone Breakdown (5 Miniature Diorama Zones)

### Zone 1: Lunchbox Row (`X = 0–30`, `Y = 1.2 → 2.2`)

![Level 3 Zone 1 Diorama Concept: Lunchbox Row](images/level_3/zone1_lunchbox_row.jpg)

* **Diorama Look:** Colorful retro metal and insulated school lunchboxes (blue, red, yellow, green) lined up along a sunlit wooden cafeteria bench, littered with tiny foil-wrapped sandwiches and miniature juice boxes with bendy straws.
* **Obstacles:** Chunky **Juice Boxes** (`BlockDef`, walk around or single-jump over) and **Foil-Wrapped Sandwich** low speed-bumps (`H = 0.65u`).
* **Encounter (`E1` — Lunchbox Lineup, `X ≈ 15`):** 4 Scribble Grunts + 2 **Tater-Tot Tumblers** (warm-up brawl introducing Potato's crispy tumbling rivals). Breakable **Cracker Pack** at `X = 24` drops **Heart #1**.
* **Transition Up to Zone 2:** A slanted **Red-and-White Checkered Food Tray** ramp (`X = 25–32`) climbs smoothly up (`Y = 1.2 → 2.2`) onto the Cafeteria Table.

---

### Zone 2: Cafeteria Table (`X = 30–68`, `Y = 2.2`, Upper Deck `Y = 3.4`)

![Level 3 Zone 2 Diorama Concept: Cafeteria Table](images/level_3/zone2_cafeteria_table.jpg)

* **Diorama Look:** Bright speckled cream laminate cafeteria tabletop framed by sunny cafeteria windows in soft bokeh—splashed with a glossy **spilled white milk puddle**, a **giant crisp folded paper napkin** acting as a ramp up to stacked red-and-white checkered paper trays (`Y = 3.4`), chunky red **ketchup** & yellow **mustard** plastic squeeze-bottle blockers, and a wobbling translucent **red Jello-cube bounce pad** (`X = 42.5`).
* **Obstacles & Twists:**
  * **Spilled Milk Puddle** *(reuses `SurfaceKind.Paint` slippery physics)*: Heroes and Dashers alike skid across the glossy milk.
  * **Ketchup & Mustard Squeeze Bottles** *(tall solid `BlockDef`, `H = 2.0u`)*: Walk around in `Z`, double-jump over, or use as cover to bonk Dashers dizzy.
  * **Giant Folded Napkin Ramp + Red Jello-Cube Bounce Pad:** Two fun routes up to the Checkered Tray Deck (`Y = 3.4`).
  * **First Battable Meatballs:** Introduced by **Spaghetti Slingers** perched up on the checkered trays—players immediately discover that smacking a flying meatball sends it rocketing back into the Slinger.
* **Encounters (`E2` & `E3`):**
  * **E2 (Spilled Milk Brawl, `X ≈ 42`):** 3 Grunts + 2 **Tater-Tot Tumblers** + 2 **Spaghetti Slingers** lobbing battable meatballs.
  * **E3 (Checkered Tray Siege, `X ≈ 55`):** 1 Scribble Brute + 2 **Spaghetti Slingers** on the upper tray deck + 2 Eraser-Skater Dashers weaving around ketchup/mustard bottles. Drops **Heart #2** before the climb up.
* **Transition Up to Zone 3:** Two stacked plastic **Cafeteria Milk Crates** (`X = 62–69.5`, `Y = 2.2 → 2.8 → 3.4`) climb straight up onto the stainless-steel Serving Line.

---

### Zone 3: Serving Line (`X = 68–108`, `Y = 3.4`, Sneeze Guard `Y = 4.7`)

![Level 3 Zone 3 Diorama Concept: Stainless Serving Line with Baron Brainfreeze](images/level_3/zone3_serving_line.jpg)

* **Diorama Look:** Gleaming brushed **stainless-steel cafeteria serving counter** with recessed silver hot-food steam trays, backed by warm cream kitchen tile and hanging metal ladles in soft bokeh. Overhead sits a real **clear glass sneeze guard** forming a cool elevated platform (`Y = 4.7`).
* **Obstacles & Twists:**
  * **Rising Steam Vents** *(reuses `FanDef` / upward puff trigger)*: Rhythmic puffs of soft white steam rise from hot steel pans—never deal damage, just buoyantly lift jumping heroes higher (or push careless ground walkers slightly back) with a clear hissing telegraph.
  * **Translucent Lime-Green Jello-Cube Bounce Pad (`X = 73.5`):** Springs heroes cleanly onto the **Glass Sneeze Guard** (`Y = 4.7`) to flank ranged Slingers.
* **Encounter (`E4` — Level 3 Mid-Boss: Baron Brainfreeze, `X ≈ 90`):**
  * **Wave 1:** 2 **Spaghetti Slingers** on the Glass Sneeze Guard + 2 **Tater-Tot Tumblers** below.
  * **Wave 2:** **Baron Brainfreeze** (Triple-Scoop Ice Cream Sundae Tyrant) storms the Serving Line alongside 2 Grunts and 2 Slingers—heroes bounce off the Lime Jello Cube onto the Sneeze Guard to dodge his icy Scoop Slams and bat meatballs straight into his waffle bowl. Drops **Heart #3** before the steel chute.
* **Transition Down to Zone 4:** A gleaming tilted **Stainless Tray Chute** (`X = 102–110`) slides the heroes smoothly down (`Y = 3.4 → 0.8`) onto the Dish-Return Conveyor Belt.

---

### Zone 4: Dish-Return Conveyor Belt (`X = 108–144`, `Y = 0.8`, Dish Rack `Y = 2.0`)

![Level 3 Zone 4 Diorama Concept: Dish-Return Conveyor Belt](images/level_3/zone4_conveyor_belt.jpg)

* **Diorama Look:** Classic slatted dark-grey rubber-and-stainless **cafeteria dish-return conveyor belt** with subtle directional chevron markings, carrying stacks of pastel compartmentalized lunch trays, shiny rolling red apples, and a raised **Clean Dish Rack (`Y = 2.0`, `X = 122–134`)** along the back wall.
* **Signature Mechanic — Conveyor Directional Push (`FanDef` Reuse):**
  * The conveyor belt applies a steady, playful leftward push (`FanDef` directional push along `-X`, non-damaging) to every grounded fighter—so running right feels like hustling up a moving walkway, while jumping or hopping onto the **Clean Dish Rack (`Y = 2.0`)** gives stable footing.
  * Enemies get carried along the belt too, and **batted meatballs** zip extra fast down the line.
* **Obstacles & Hazards:**
  * **Rolling Red Apples & Stacked Pastel Trays** *(reuses `HazardKind.Marker` + solid `BlockDef`)*: Jump over rolling apples while fighting against the belt push.
* **Encounters (`E5` & `E6` — Peak Pre-Boss Gauntlet):**
  * **E5 (Conveyor Rush, `X ≈ 120`):** 2 Eraser-Skater Dashers + 2 **Tater-Tot Tumblers** + 2 **Spaghetti Slingers** on the Clean Dish Rack.
  * **E6 (Tray Return Chaos, `X ≈ 134`):** 2 Scribble Brutes + 2 **Spaghetti Slingers** + 2 Dashers with rolling apples & rapid meatball volleys—peak co-op batting mayhem. Breakable **Snack Tray** drops **Heart #4**.
* **Transition Up to Zone 5:** Two colorful **Pastel Lunch Tray Stairs (`Y = 0.8 → 1.4 → 2.0`)** (`X = 139–145`) lead up onto the Mystery Meat Counter.

---

### Zone 5: Mystery Meat Counter — Final Boss Arena (`X = 144–175`, `Y = 2.0`, Flanking Trays `Y = 3.3`)

![Level 3 Zone 5 Diorama Concept: Mystery Meat Counter Final Boss Arena with King Mega-Melt](images/level_3/zone5_mystery_meat_boss.jpg)

* **Diorama Look:** A wide gleaming brushed **stainless-steel serving counter** with a taped-down red-and-white checkered paper mat forming the Boss Ring, backed by a warm sunlit cafeteria kitchen pass-through window, heat-lamp glow, a shiny silver serving cloche, and a hanging chalkboard menu reading **`"TODAY'S SPECIAL: ???"`**.
* **Geometry & Arena Toys:**
  * Wide flat arena (`Width = 18`, `Depth = 6.0`, `Y = 2.0`).
  * **Two Flanking Stacks of Pastel Cafeteria Trays (`Y = 3.3`)** on the far left and right edges—act as elevated perches *and* sturdy bumpers for baiting **King Mega-Melt's Bun-Charge**.
  * **Two Translucent Jello-Cube Bounce Pads** (Red on left, Lime on right, `PadDef.Late = true` or active from start) for high-flying aerial meatball batting.
* **Encounter (`E7` — Level 3 Final Boss: King Mega-Melt, `X ≈ 160`):**
  * **Phase 1 (100%–50% HP):** Alternates **Cheesy Belly-Slam (`BossSlam`)**, **Sesame Bun-Charge (`BossCharge` — bait into the flanking tray stacks to stun)**, and tossing **2 Battable Meatballs** that players can smack right back into his patties for bonus damage.
  * **Phase 2 (50%–0% HP — "EXTRA CHEESE MELTDOWN"):**
    * Drops **Heart #5** onto a flanking tray stack and wakes up both **Red & Lime Jello-Cube Bounce Pads**.
    * **Sizzle-Gravy Shockwave (`HazardKind.InkWave`):** Slams the counter to send a golden-orange sizzling grease/cheese wave ring across the mat—single-jump or Jello-bounce over it.
    * **Mega-Meatball Volley:** Hurls a glowing oversized **Mega-Meatball** right down the center—if *any* hero bats it back with an attack, it smacks King Mega-Melt dead-center, popping his toothpick crown and dropping him straight into an extended **Dizzy/Tired** punish window.
  * **Victory:** Defeating King Mega-Melt pops him into a festive shower of harmless confetti lettuce & sesame seeds, the silver cloche pops open revealing the next golden quest item, and Potato & Kiwi lead the victory dance.

---

## 4. Level 3 Bosses & New Cafeteria Bad Guys

### Mid-Boss (Zone 3): Baron Brainfreeze — *The Triple-Scoop Sundae Tyrant*
![Baron Brainfreeze — Level 3 Mid-Boss Wax-Crayon Sprite](images/level_3/boss_baron_brainfreeze.jpg)

| Attribute | Spec |
|---|---|
| **Sim Archetype** | Upgraded `EnemyKind.Captain` (or `EnemyKind.BaronBrainfreeze`) |
| **Base HP (1P)** | `360 HP` *(step up from Level 2's 320 HP Locker Troll)* |
| **Visual Silhouette** | Wobbly triple-scoop crayon sundae (mint-green, strawberry-pink, vanilla-cream with fudge drips & crowned maraschino cherry) in a golden waffle bowl, swinging a giant silver ice-cream scoop |
| **Moveset** | 1) **Scoop Smash (`CaptainSlam`, `Heavy = true`)**: Armored overhead smash with his silver scoop, leaving a frosty puddle decal briefly. <br/>2) **Chilly Sweep (`CaptainSweep`)**: Wide horizontal scoop sweep across the steel Serving Line (jumpable via Steam Vents or Lime Jello Cube). |
| **Personality** | Perpetually shivering and furious that the Serving Line's hot steam vents keep melting his waffle bowl. |

### Final Boss (Zone 5): King Mega-Melt — *The Triple-Stack Cafeteria Monarch*
![King Mega-Melt — Level 3 Final Boss Wax-Crayon Sprite](images/level_3/boss_king_megamelt.jpg)

| Attribute | Spec |
|---|---|
| **Sim Archetype** | Upgraded `EnemyKind.Boss` (or `EnemyKind.KingMegaMelt`) |
| **Base HP (1P)** | `900 HP` *(step up from Level 2's 800 HP Hall Monitor)* |
| **Visual Silhouette** | Colossal wide triple-patty cheeseburger with an olive-topped toothpick crown, slanted green pickle-slice eyebrows, drippy melted yellow cheddar fangs, stubby brown fists, and dark-grey boots |
| **Moveset** | 1) **Sesame Bun-Charge (`BossCharge`, `Heavy = true`)**: Bulldozes across the checkered mat; baiting him into the flanking tray stacks pops him dizzy. <br/>2) **Sizzle Shockwave (`BossInkSlam` → `HazardKind.InkWave`)**: Expanding jumpable golden-orange sizzle ring across the counter. <br/>3) **Mega-Meatball Lob (Battable):** Hurls an oversized meatball—bat it back with any Hero Attack for huge reflected damage + instant dizzy stun. |

### Two New Regular Cafeteria Bad Guys *(shown in Zones 1–4 Diorama Mockups)*
1. **Tater-Tot Tumbler (`Zone 1+`, `45 HP`):** Potato's grumpy golden-brown crispy cousin—hops and tumbles aggressively in arcs across trays and milk puddles (reuses `Hopper` archetype with a slightly faster tumble).
2. **Spaghetti Slinger (`Zone 2+`, `50 HP`):** A tangled yellow crayon spaghetti-ball wearing a tiny white paper chef hat—stays on high tiers (Checkered Trays, Glass Sneeze Guard, Clean Dish Rack) and lobs **Battable Meatballs** instead of chalk, giving players baseball-batting counterplay all level long.

---

## 5. Signature Mechanic Spec: Battable Meatballs

| Property | Behavior |
|---|---|
| **Spawned By** | **Spaghetti Slingers** (regular meatballs) and **King Mega-Melt** (oversized Mega-Meatballs) |
| **Incoming Flight** | Travels in a readable medium-speed parabolic arc (`HazardKind.Meatball`, similar to `Chalk` but with a generous hurtbox `Half = (0.7, 0.7, 0.7)`) |
| **Batting Rule (`HitResolver`)** | When any Hero's active `HitBox` overlaps a live incoming `Meatball` (including `Jab1`, `Hook`, `Air1–3`, `DashAttack`, `Launcher`), flip `Meatball.Reflected = true`, reverse `Vel.X` at `1.6x` speed aimed toward the nearest enemy/thrower, trigger a crisp `4`-tick hitstop + bright yellow `HitStar` + *crack!* SFX, and award `+6` Ultimate meter. |
| **Reflected Impact** | Hits enemies (and Bosses) for `28 dmg` (regular) / `65 dmg + instant Tired stun` (Mega-Meatball), with juicy knockback—turning food-fight defense into satisfying co-op offense. |

---

## 6. Difficulty Curve & Pacing Schedule (1–4 Players)

| # | Zone & X | Encounter Name | Base 1P Composition | `ExtraAttackers` | Terrain / Hazard Twist |
|---|---|---|---|---|---|
| **E1** | Z1 (`X = 15`) | Lunchbox Lineup | W1: 4 Grunts + 2 **Tater-Tots** | `0` | Juice boxes & foil sandwich hops; Cracker Pack drops **Heart #1** |
| **E2** | Z2 (`X = 42`) | Spilled Milk Brawl | W1: 3 Grunts + 2 **Tater-Tots** + 2 **Slingers** | `+1` | Spilled milk slip (`Paint`) + ketchup/mustard blockers + Red Jello pad + first **battable meatballs** |
| **E3** | Z2 (`X = 55`) | Checkered Tray Siege | W1: 1 Brute + 2 **Slingers** + 2 Dashers | `+1` | Napkin ramp up to Checkered Trays (`Y = 3.4`); drops **Heart #2** |
| **E4** | Z3 (`X = 90`) | **Mid-Boss: Baron Brainfreeze** | W1: 2 **Slingers** + 2 **Tater-Tots** · W2: **Baron Brainfreeze** + 2 **Slingers** + 2 Grunts | `+1` | Stainless steel + **Steam Vents** + **Glass Sneeze Guard (`Y = 4.7`)** + Lime Jello pad; drops **Heart #3** |
| **E5** | Z4 (`X = 120`) | Conveyor Rush | W1: 2 Dashers + 2 **Tater-Tots** + 2 **Slingers** | `+1` | **Conveyor Belt Push (`FanDef`)** + rolling apples (`Marker`) + Clean Dish Rack (`Y = 2.0`) |
| **E6** | Z4 (`X = 134`) | Tray Return Chaos | W1: 2 Brutes + 2 **Slingers** + 2 Dashers | `+1` | Conveyor push + rapid meatball volleys; Snack Tray drops **Heart #4** |
| **E7** | Z5 (`X = 160`) | **Boss: King Mega-Melt** | 2-Phase **King Mega-Melt** + periodic **Tater-Tot**/Grunt pairs | `+2` | Checkered Mystery Meat Counter + Flanking Trays (`Y = 3.3`) + Red/Lime Jello Pads + **Battable Mega-Meatballs** + Sizzle `InkWave` |

---

## 7. Engine Mapping onto Existing `Sim` Primitives

| Level 3 Feature | Existing `Sim` Primitive on `main` | Small Delta Needed (When Implementing) |
|---|---|---|
| **Jello-Cube Bounce Pads (Red & Lime)** | `PadDef` | Zero sim change—new translucent Jello visual skin + squish animation |
| **Dish-Return Conveyor Belt Push** | `FanDef` | Reuse `FanDef` with steady horizontal push along `-X` across the conveyor zone |
| **Serving Line Steam Vents** | `FanDef` (or periodic `PadDef` lift) | Gentle periodic upward/outward puff zone; zero damage |
| **Spilled Milk Puddle** | `SurfaceKind.Paint` | Reuse `Paint` slip physics with glossy white milk puddle decal |
| **Rolling Apples** | `HazardKind.Marker` + `HazardCue` | Reuse `Marker` rolling lane hazard with shiny red apple visual |
| **Battable Meatballs** | `HazardKind.Meatball` *(new)* | ~30 lines in `HitResolver` + `HazardRules`: hero hitbox flips `Reflected = true`, reverses velocity toward enemies, damages/stuns on enemy contact |
| **Baron Brainfreeze & King Mega-Melt** | `EnemyKind.Captain` & `EnemyKind.Boss` | Reuse Captain/Boss brains with Level 3 rigs, HP tuning, & Mega-Meatball throw in Boss moveset |

# Art Direction: Tactile Miniature Diorama World + Wax-Crayon Cutout Characters

All five zones of **Level 1: The Great Desk Escape** envisioned in a **warm miniature 3D classroom diorama** style—tactile real-world materials, golden sunlight, soft cast shadows, gentle background depth-of-field, and **no dark outlines on the environment**—paired with flat **hand-drawn wax-crayon paper-cutout characters**.

## Visual Goals

- **Instant 4-player readability:** Removing dark cartoon outlines from the world lets chunky charcoal-crayon heroes and bad guys (framed by a subtle white paper-cutout edge) pop cleanly off busy classroom surfaces.
- **Reinforces the premise:** The story is about a kid's sketchbook drawings coming to life across a real classroom desk to rescue a stolen pencil case. Grounding flat crayon standees on real oak wood, woven rugs, sunlit window sills, and cloth-bound books sells that magic immediately.
- **Effortless elevation and obstacle reading:** Soft directional sunlight and real contact shadows under stacked books, lunchboxes, plant pots, erasers, and ramps make height (`Y`) and lane depth (`Z`) immediately clear at a glance.

---

## Zone 1: The Open Notebook Desk

![Zone 1 Open Notebook Desk — Miniature Diorama Concept](images/art_direction/zone1_desk.jpg)

## Zone 2: The Art Supply Cubby

![Zone 2 Art Supply Cubby — Miniature Diorama Concept](images/art_direction/zone2_cubby.jpg)

## Zone 3: The Sunlit Window Sill & Corkboard

![Zone 3 Sunlit Window Sill — Miniature Diorama Concept](images/art_direction/zone3_windowsill.jpg)

## Zone 4: The Art Table Gauntlet

![Zone 4 Art Table Gauntlet — Miniature Diorama Concept](images/art_direction/zone4_art_table.jpg)

## Zone 5: The Pencil Case Throne (Boss Stage)

![Zone 5 Pencil Case Throne Boss Stage — Miniature Diorama Concept](images/art_direction/zone5_boss.jpg)

---

## Building This 3D Diorama World in Unity 6 URP

The practical sweet spot for a small team in Unity 6 URP is a **3-layer hybrid**—avoiding flat single-image backdrops for playable areas (which break parallax, Z-occlusion, and elevation shadows) while keeping 3D modeling lightweight:

| Layer | Approach | Why It Works |
|---|---|---|
| **1. Walkable Floors, Tiers & Boxy Props** *(desks, textbooks, dictionaries, rulers, lunchboxes, clipboards, erasers, alphabet blocks)* | **Simple 3D meshes in Unity** (ProBuilder / beveled primitives) + ~8–10 small **Blender** hero props *(potted plant, coiled spring, paperclip, #2 pencil, crayon, paper airplane, spiral wire, pencil case)* | Most classroom supplies are simple beveled boxes and cylinders. Real 3D geometry gives true elevation shadows, clean Z-occlusion, and natural scrolling parallax automatically. |
| **2. Surface Materials & Decals** *(oak planks, checkered woven rug, crinkled butcher paper, lined notebook pages, book cloth, glossy glue & paint puddles)* | **Tileable textures + CC0 PBR maps** plugged into **URP Lit Materials** | High-gloss wet glue/paint (`Smoothness ~0.92`) next to matte rug/paper (`Smoothness ~0.12`) under **one warm Directional Light + Soft Shadows** creates most of the tactile miniature look with minimal modeling. |
| **3. Far Background Wall & Set-Dressing** *(open notebook backdrop, cubby shelves, corkboard, art-room wall, storm sketchbook)* | **Layered 2.5D textured backdrop strips** *or* simple low-poly 3D shelves, softened with **URP Depth of Field (Bokeh)** | Because the far background sits gently out of focus behind the playable belt, textured backdrop strips blend seamlessly at a fraction of the asset cost. |
| **4. Characters (Heroes & Bad Guys)** | **Keep `PuppetFighterView` + wax-crayon sprites** + add a white paper-cutout border & URP shadow casting | Zero rework of the animation/rigging system; adding a crisp white cutout edge and a cast shadow onto the 3D floor sells the paper-standee look immediately. |

### Recommended Build Order

1. **Lighting & Camera Pass:** Add one warm golden URP Directional Light (soft shadows enabled), warm ambient fill, and a subtle URP Volume with **Depth of Field (Bokeh)** focused on the playable `Z` belt plus warm ACES color grading.
2. **Zone 1 Vertical Slice:** Replace the flat desk/book/eraser/pencil planes in Zone 1 with simple beveled 3D Unity/ProBuilder meshes using warm oak wood, cloth book, and pink rubber URP Lit materials, plus a softly blurred lined-notebook backdrop.
3. **Standee Shader Polish:** Add a crisp white paper-cutout rim + shadow-caster pass to `Puppet.shader` so wax-crayon heroes and bad guys cast real shadows onto the 3D desk and books.
4. **Roll Out Zones 2–5:** Reuse the same small prop kit (books, rulers, spring erasers, blocks, puddles) and swap floor/backdrop materials per zone.

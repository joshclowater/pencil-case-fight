# Level design: how big things are

**Our heroes are tiny paper figures on an adventure through a giant, real-life world. The world never shrinks to their size.**

Read this before adding a level, a zone, an obstacle or a decoration. Where the obstacles go is explained in the [README](../README.md).

## The rules

1. **Everything has one scale.** 1 unit is 5 cm, and a hero is 10 cm (2 units) tall, for every level and every zone.
2. **Things fit each other first.** A mitten next to a pushpin has to look like a mitten next to a pushpin. Players notice two neighbours that do not match sooner than they notice a wrong size on its own.
3. **Big things are big.** A school bag, a mop bucket or a water fountain towers over the heroes and runs off the edge of the screen. Show the part that fits. Never shrink the whole thing to get it into the picture.
4. **An obstacle is a real thing that already has the size you need.** Need something 6 to 7 cm high? Take a paper cup, a stack of flash cards or a milk carton, not a tiny traffic cone.
5. **Small details stay small.** Zip teeth, stitches, screws, wood grain, letters and the marks on a ruler have their real size too. A giant is believable because its details are small and there are many of them.

## How much leeway there is

| What | How close to its real size |
|---|---|
| Decoration, and anything people know well | Within about 10% |
| What heroes stand on, climb or bump into | Up to about 25% off, when the jump or the path needs it |
| The path itself | Free: which things lie where, and how they line up, is up to the design |
| Far away and blurry | A little more forgiving, but still no toy versions of big things |
| Heroes, enemies, pickups and effects | Not part of the real world, so these rules do not apply |

If a thing needs more than 25%, pick another thing.

## What fits on the screen

- The screen is about 16 units (80 cm) wide.
- Behind the path one sees only about 5 to 6 units (25 to 30 cm) up from the floor, and the players' cards cover roughly the top fifth of that.

So a 41 cm school bag shows its lower half with the pocket, a locker the bottom of its door, and a fountain only its foot. Two things make that work:

- **A giant has to be recognised by the part one sees.** Put its typical detail low enough: the pocket and buckle of a bag, the wheels and warning sign of a mop bucket, the slots in a locker door.
- **Complete small things tell how big it is.** Put a pencil, a coin, a paper clip, a pushpin or some crumbs next to it.

## Sizes to start from

| Thing | Real size | Next to a hero |
|---|---|---|
| Pushpin | 2.3 cm | Up to the knee |
| Paper cup | 6.7 cm | Two thirds of a hero |
| Cap | 13 cm high | Taller than a hero |
| Child's mitten | 17 cm long | Almost two heroes long |
| Pencil | 19 cm | Almost two heroes long |
| Water bottle | 24 cm | More than two heroes high |
| Sneaker | 25 cm long | Two and a half heroes long |
| School bag | 41 cm | Four heroes, runs off the screen |
| Mop bucket | 45 cm | Four and a half heroes, runs off the screen |
| Locker | 180 cm | Eighteen heroes, only its foot or one door fits |

The full list is `SIZES` in [`real.py`](../Tools/Art/diorama/real.py), in centimetres. Add new things there, measured or looked up, and use `size("name")` and `cm(x)` in the models instead of typing numbers.

## What went wrong before

The first version of level 2 had things that were shrunk to the size of the heroes:

| Wrong | Right |
|---|---|
| Mittens hardly bigger than the pushpins next to them | One real mitten, as long as almost two heroes |
| Whole school bags that fit on the screen | Real bags of which one sees the lower half |
| A whole mop and bucket, as toys | The strings of the mop, and the wheels and lower wall of the bucket |
| A whole water fountain on the wall | The foot of a standing fountain |
| Little warning cones as cover | Paper cups, which really are that small |

## Obstacles the heroes can use

- No step or ledge is higher than 1.3 units (6.5 cm). The game refuses anything higher than a jump, and checks slopes too.
- Look for the height first, then for the thing: books, boxes and folders lie flat or lean, and that gives most heights and ramps.

## Make every level feel like its own stage

Changing the art and props is not enough if every level runs the same structure underneath. When designing or revising a level, vary the shape and rhythm—not just the theme:

1. **Vary the opening.** Do not open every level with the same static warm-up lock. Mix classic locks with open-scroll running skirmishes or obstacle dashes so a level can start moving right away.
2. **Earn every camera lock (4 to 5 max).** Fewer, distinct fights beat seven identical wave-locks. Give at least one encounter a non-standard objective (smash a barricade to open the way, survive a moving belt, or bat projectiles back at unreachable ranged foes).
3. **Move and twist the mid-boss.** Do not always drop a `CaptainSlam`/`CaptainSweep` mini-boss into Zone 3 in front of a back shelf. Vary *where* it shows up (e.g. a slippery Zone 4 ambush) and *how* players beat it (e.g. luring it onto an environmental hazard to stun it).
4. **Never reuse a boss arena floorplan.** Each boss room should have its own silhouette, elevation layout, and primary win loop—not the same two flanking stacks and two front bounce pads with swapped art. See [level_variety_overhaul.md](level_variety_overhaul.md) for the Levels 1–3 overhaul plan.

## Check it

1. **Measure.** This prints every thing in centimetres, to compare with `SIZES`. Leave out `--level 2` for level 1, or write `--level 3`:

```bash
blender -b --factory-startup -P Tools/Art/diorama/level.py -- --level 2 --sizes Hooks
```

2. **Look for things that pass through each other:**

```bash
blender -b --factory-startup -P Tools/Art/diorama/level.py -- --level 2 --check
```

3. **Look at it in the game.** The `StagePictures` play mode test, with `PCF_SHOTS` set to a folder, saves a picture of every part of all levels with heroes in it.
4. **Ask of every two neighbours:** would these look like this next to each other on a real table? Best ask somebody who has not seen the plans.

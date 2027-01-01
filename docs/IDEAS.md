# Ideas for later

Not planned, not built. Things that came up and should not be forgotten.

## Ask a friend to swap heroes

No two players can be the same hero, so with four players nobody can change during a run. The swap button only shakes the picture and says "Everyone else is taken".

- **Idea:** pressing swap then asks the others to trade. Whoever presses swap as well, within a few seconds, changes places with them.
- **Where it goes:** `GameSim.Cycle`, at the spot that sends `HeroTaken`. Both heroes have to change in the same tick, because `Holder` treats every hero of a seated player as taken.
- **To decide:** how the request looks above a hero, how long it lasts, what happens when two players ask at once, and whether it should also work with fewer than four players.

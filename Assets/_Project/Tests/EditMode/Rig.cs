using System;
using System.Collections.Generic;

namespace PencilCase.Sim.Tests
{
    /// <summary>A sim plus shortcuts for driving it from a test.</summary>
    public sealed class Rig
    {
        public readonly GameSim Sim;
        public readonly PlayerCommand[] Cmd = new PlayerCommand[GameSim.MaxPlayers];
        public readonly List<SimEvent> Log = new List<SimEvent>();

        public Rig(int players = 1, bool training = false, uint seed = 1, Action<GameContent> edit = null)
        {
            var content = DefaultContent.Create();
            content.Levels = new[] { content.Levels[0] };
            content.Levels[0].Stage = new StageDef(); // Flat and empty, unless a test brings its own.
            edit?.Invoke(content);
            Sim = new GameSim(content, DefaultContent.Heroes(), seed, training);
            for (var i = 0; i < players; i++) Sim.Join(i, i);
            Sim.Begin(); // Straight past the select screen.
            Tick();
            // Land, and drop the arrival protection so tests start from a plain state.
            for (var i = 0; i < 60; i++) Tick();
            for (var i = 0; i < players; i++) Body(i).Invuln = 0;
        }

        /// <summary>A game with content of its own, and nobody in it yet.</summary>
        public Rig(GameSim sim) { Sim = sim; }

        /// <summary>A single hero alone on an endless empty field.</summary>
        public static Rig Empty(int players = 1, Action<GameContent> edit = null) =>
            new Rig(players, false, 1, c => { c.Levels[0].Arenas = new[] { new ArenaDef { LockX = 100000f, Waves = c.Levels[0].Arenas[0].Waves } }; edit?.Invoke(c); });

        public Fighter Body(int i = 0) => Sim.Slots[i].Body;
        public PlayerSlot Slot(int i = 0) => Sim.Slots[i];

        public void Tick()
        {
            Sim.Tick(Cmd);
            Log.AddRange(Sim.Events);
            for (var i = 0; i < Cmd.Length; i++) Cmd[i] = default;
        }

        public void Tick(int n) { for (var i = 0; i < n; i++) Tick(); }

        public void Press(Btn b, float x = 0, float z = 0, int slot = 0) { Cmd[slot] = new PlayerCommand(x, z, b, b); Tick(); }
        public void Hold(Btn b, float x = 0, float z = 0, int slot = 0) { Cmd[slot] = new PlayerCommand(x, z, Btn.None, b); Tick(); }

        public Fighter AddEnemy(EnemyKind kind, float dx, float dz = 0, float hp = -1)
        {
            var def = Sim.Content.Enemy(kind); var p = Body().Pos;
            var e = new Fighter
            {
                Id = Sim.NextId(), Def = def, BodyHalf = def.BodyHalf, MaxHp = hp > 0 ? hp : def.MaxHp, Hp = hp > 0 ? hp : def.MaxHp,
                Pos = new Vec3(p.X + dx, Body().Ground, p.Z + dz), Ground = Body().Ground, Facing = -1, Cooldown = 100000, GroupIndex = -1
            };
            Sim.Fighters.Add(e);
            return e;
        }

        public void HurtHero(int slot, float amount) => Sim.Hurt(Body(slot), null, amount);

        public int Count(SimEventType t) { var n = 0; foreach (var e in Log) if (e.Type == t) n++; return n; }
    }
}

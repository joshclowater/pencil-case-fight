using System;
using System.Collections.Generic;

namespace PencilCase.Sim
{
    /// <summary>
    /// The floor an attack is about to sweep, for warning players. A charge is played ahead with the real movement rules, so
    /// it goes down off ledges, along ramps and ends where the charge will crash. Changes nothing in the game.
    /// </summary>
    public sealed class DangerPath
    {
        /// <summary>A straight piece of floor, in the direction of the attack. Two pieces at different heights meet at an edge.</summary>
        public struct Stretch { public float X0, Y0, X1, Y1; }

        public readonly List<Stretch> Stretches = new List<Stretch>();
        private readonly List<float> _cuts = new List<float>();
        private readonly Fighter _ghost = new Fighter();

        public void Plan(Fighter f, GameSim sim)
        {
            Stretches.Clear();
            var box = f.HitBox(f.Move.Hits[0]); var way = f.Facing; var charge = f.Move.LungeSpeed > 0f;
            float from = box.Center.X - box.Half.X * way, reach = box.Center.X + box.Half.X * way - f.Pos.X;
            Walk(from, (charge ? ChargeEnd(f, sim) : f.Pos.X) + reach, box.Center.Z, way, charge, sim);
        }

        private float ChargeEnd(Fighter f, GameSim sim)
        {
            var g = _ghost; var m = f.Move;
            g.Def = f.Def; g.BodyHalf = f.BodyHalf; g.Facing = f.Facing;
            g.Pos = f.Pos; g.Ground = f.Ground; g.GlideX = f.GlideX; g.GlideZ = f.GlideZ;
            g.StartMove(m); g.MoveTime = m.LungeFrom;
            g.Vel = new Vec3(f.Facing * m.LungeSpeed, 0f, 0f); g.Bumped = false;
            for (var t = m.LungeFrom; t < m.LungeTo && !g.Bumped; t++) { Motor.Move(g, sim); g.Vel.X = f.Facing * m.LungeSpeed; }
            return g.Pos.X;
        }

        private void Walk(float from, float to, float z, int way, bool charge, GameSim sim)
        {
            const float hair = 0.01f;
            var ground = sim.Stage.Terrain;
            ground.Edges(Math.Min(from, to) + hair, Math.Max(from, to) - hair, z, _cuts);
            _cuts.Sort();
            if (way < 0) _cuts.Reverse();
            _cuts.Add(to);
            var x = from;
            foreach (var cut in _cuts)
            {
                if ((cut - x) * way < 3f * hair) continue;
                var s = new Stretch { X0 = x, X1 = cut, Y0 = ground.Floor(x + hair * way, z), Y1 = ground.Floor(cut - hair * way, z) };
                x = cut;
                if (Stretches.Count > 0)
                {
                    var last = Stretches[Stretches.Count - 1];
                    if (charge && s.Y0 > last.Y1 + sim.Tuning.StepHeight) return; // This is what it crashes into.
                    var bend = (s.Y1 - s.Y0) / (s.X1 - s.X0) - (last.Y1 - last.Y0) / (last.X1 - last.X0);
                    if (Math.Abs(s.Y0 - last.Y1) < 0.03f && Math.Abs(bend) < 0.05f)
                    {
                        last.X1 = s.X1; last.Y1 = s.Y1; Stretches[Stretches.Count - 1] = last; // The same floor going on.
                        continue;
                    }
                }
                Stretches.Add(s);
            }
        }
    }
}

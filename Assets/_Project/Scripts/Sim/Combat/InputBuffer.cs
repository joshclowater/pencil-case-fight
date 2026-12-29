using System;

namespace PencilCase.Sim
{
    public struct Press
    {
        public int Age;
        public float X, Z;
        /// <summary>+1 or -1 when the stick was freshly flicked up or down, else 0. Holding a direction to walk is not a flick.</summary>
        public int Flick;
    }

    /// <summary>Remembers recent presses, so an input made slightly early still counts.</summary>
    public sealed class InputBuffer
    {
        private const int Empty = int.MaxValue;
        private readonly Press[] _p = new Press[4];
        private int _zone, _zoneTicks;

        public InputBuffer() { Clear(); }

        public void Clear()
        {
            for (var i = 0; i < _p.Length; i++) _p[i].Age = Empty;
            _zone = 0; _zoneTicks = 0;
        }

        public void Push(in PlayerCommand c, Tuning t)
        {
            // Timed from when the stick left the middle, so wobbling while walking up is never a new flick.
            var zone = Math.Abs(c.MoveZ) >= 0.4f ? Math.Sign(c.MoveZ) : 0;
            var vertical = Math.Abs(c.MoveZ) > 0.75f && Math.Abs(c.MoveX) < 0.4f;
            if (zone == _zone) _zoneTicks++; else { _zone = zone; _zoneTicks = 0; }
            for (var i = 0; i < _p.Length; i++)
            {
                if ((c.Pressed & (Btn)(1 << i)) == 0) continue;
                _p[i] = new Press { Age = 0, X = c.MoveX, Z = c.MoveZ, Flick = vertical && _zoneTicks <= t.FlickTicks ? _zone : 0 };
            }
        }

        public bool Peek(Btn b, Tuning t, out Press press)
        {
            press = _p[Index(b)];
            return press.Age < Window(b, t);
        }

        /// <summary>
        /// Uses a press and forgets everything pressed at the same time or before it. Without this, an old
        /// mashed Attack would fire straight after a panic Dodge.
        /// </summary>
        public void Consume(int age)
        {
            for (var i = 0; i < _p.Length; i++) if (_p[i].Age >= age) _p[i].Age = Empty;
        }

        public void Drop(Btn b) => _p[Index(b)].Age = Empty;

        public void Tick()
        {
            for (var i = 0; i < _p.Length; i++) if (_p[i].Age != Empty) _p[i].Age++;
        }

        private static int Index(Btn b) => b == Btn.Attack ? 0 : b == Btn.Jump ? 1 : b == Btn.Special ? 2 : 3;
        private static int Window(Btn b, Tuning t) =>
            b == Btn.Guard ? t.GuardBuffer : b == Btn.Jump ? t.JumpBuffer : b == Btn.Special ? t.SpecialBuffer : t.AttackBuffer;
    }
}

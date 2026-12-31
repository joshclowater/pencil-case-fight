using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>The camera waits for whoever is last, as long as they are playing.</summary>
    public class CameraTests
    {
        private static readonly PlayerCommand Right = new PlayerCommand(1, 0);
        /// <summary>Steps on the spot, so the player counts as playing without going anywhere.</summary>
        private static PlayerCommand Fidget(int tick) => new PlayerCommand(0, tick % 2 == 0 ? 0.5f : -0.5f);

        /// <summary>Both have walked on together, so the view has already begun to move.</summary>
        private static Rig Walking()
        {
            var r = Rig.Empty(2);
            for (var i = 0; i < 200; i++) { r.Cmd[0] = Right; r.Cmd[1] = Right; r.Tick(); }
            Assert.Greater(r.Sim.Stage.CameraX, 3f);
            return r;
        }

        [Test]
        public void RunningAheadNeverDragsTheLastPlayer()
        {
            var r = Walking(); var t = r.Sim.Tuning; var x = r.Body(1).Pos.X;
            for (var i = 0; i < 900; i++) { r.Cmd[0] = Right; r.Cmd[1] = Fidget(i); r.Tick(); }
            Assert.AreEqual(x, r.Body(1).Pos.X, 0.1f, "the last player was moved");
            Assert.LessOrEqual(r.Sim.Stage.CameraX, r.Body(1).Pos.X + t.CameraRearReach + 0.1f);
            Assert.Greater(r.Body(0).Pos.X, r.Sim.Stage.CameraX + 5f, "the leader may still walk to the edge");
        }

        [Test]
        public void TheCameraMovesOnOnceTheLastPlayerDoes()
        {
            var r = Walking();
            for (var i = 0; i < 600; i++) { r.Cmd[0] = Right; r.Cmd[1] = Fidget(i); r.Tick(); }
            var held = r.Sim.Stage.CameraX;
            for (var i = 0; i < 300; i++) { r.Cmd[0] = Right; r.Cmd[1] = Right; r.Tick(); }
            Assert.Greater(r.Sim.Stage.CameraX, held + 5f);
        }

        [Test]
        public void AnIdlePlayerHoldsTheCameraOnlyForAWhile()
        {
            var r = Walking(); var t = r.Sim.Tuning; var x = r.Body(1).Pos.X;
            while (r.Slot(1).InputIdleTicks < t.CameraIdleTicks - 1) { r.Cmd[0] = Right; r.Tick(); }
            Assert.LessOrEqual(r.Sim.Stage.CameraX, x + t.CameraRearReach + 0.1f);
            for (var i = 0; i < 300; i++) { r.Cmd[0] = Right; r.Tick(); }
            Assert.Greater(r.Sim.Stage.CameraX, x + 10f, "one idle player blocks everyone");

            // Touching the controls makes them count again at once.
            var held = r.Sim.Stage.CameraX;
            for (var i = 0; i < 300; i++) { r.Cmd[0] = Right; r.Cmd[1] = Fidget(i); r.Tick(); }
            Assert.AreEqual(held, r.Sim.Stage.CameraX, 0.2f);
        }

        [Test]
        public void ALittleStickDriftStillCountsAsIdle()
        {
            Assert.IsTrue(new PlayerCommand(0.1f, -0.1f).Idle);
            Assert.IsFalse(new PlayerCommand(0.5f, 0).Idle);
            Assert.IsFalse(new PlayerCommand(0, 0, Btn.None, Btn.Guard).Idle);
        }

        [Test]
        public void ALonePlayerStaysInTheMiddle()
        {
            var r = Rig.Empty();
            for (var i = 0; i < 300; i++) { r.Cmd[0] = Right; r.Tick(); }
            Assert.AreEqual(r.Body().Pos.X, r.Sim.Stage.CameraX, 0.3f);
        }
    }
}

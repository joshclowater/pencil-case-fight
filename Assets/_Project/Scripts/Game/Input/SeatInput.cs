using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;

namespace PencilCase.Game.Input
{
    /// <summary>
    /// Sits beside PlayerInput on the object PlayerInputManager spawns. It only carries input and is never a
    /// character, so a hero going down or being swapped can never unpair a controller.
    /// </summary>
    [RequireComponent(typeof(PlayerInput))]
    public sealed class SeatInput : MonoBehaviour
    {
        private static readonly string[] Names = { "Attack", "Jump", "Special", "Guard", "CycleHero", "Start" };

        private InputAction _move;
        private readonly InputAction[] _buttons = new InputAction[6];
        private Btn _latched;
        private Btn _held;
        private Vector2 _stick;

        public PlayerInput Player { get; private set; }
        public bool Lost { get; private set; }

        public void Init(PlayerInput player)
        {
            Player = player;
            _move = player.actions.FindAction("Move", true);
            for (var i = 0; i < Names.Length; i++) _buttons[i] = player.actions.FindAction(Names[i], true);
            player.onDeviceLost += OnLost;
            player.onDeviceRegained += OnRegained;
        }

        private void OnDestroy()
        {
            if (Player == null) return;
            Player.onDeviceLost -= OnLost;
            Player.onDeviceRegained -= OnRegained;
        }

        private void OnLost(PlayerInput _) => Lost = true;
        private void OnRegained(PlayerInput _) => Lost = false;

        /// <summary>Once per rendered frame. Presses are kept until a game tick uses them, so none are ever dropped.</summary>
        public void Sample()
        {
            _held = Btn.None;
            for (var i = 0; i < _buttons.Length; i++)
            {
                var b = (Btn)(1 << i);
                if (_buttons[i].WasPressedThisFrame()) _latched |= b;
                if (_buttons[i].IsPressed()) _held |= b;
            }
            _stick = _move.ReadValue<Vector2>();
        }

        public PlayerCommand Take()
        {
            var c = new PlayerCommand(Mathf.Clamp(_stick.x, -1f, 1f), Mathf.Clamp(_stick.y, -1f, 1f), _latched, _held);
            _latched = Btn.None;
            return c;
        }

        /// <summary>Instead of Sample, while the devices cannot be trusted: nothing is pressed, held or pushed.</summary>
        public void Forget() { _latched = _held = Btn.None; _stick = Vector2.zero; }
    }
}

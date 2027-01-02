using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;

namespace PencilCase.Game.Input
{
    /// <summary>Turns controllers and keyboard halves into seats. The only class that knows devices exist.</summary>
    [RequireComponent(typeof(PlayerInputManager))]
    public sealed class InputHub : MonoBehaviour
    {
        public const string PadScheme = "Gamepad", LeftScheme = "KeyboardLeft", RightScheme = "KeyboardRight";

        /// <summary>Long enough for the old key states to arrive after the window comes back, too short to notice.</summary>
        private const int SettleFrames = 2;

        private PlayerInputManager _manager;
        private int _settling;
        private readonly SeatInput[] _seats = new SeatInput[GameSim.MaxPlayers];

        private void Awake() => _manager = GetComponent<PlayerInputManager>();
        private void OnEnable() => InputSystem.onDeviceChange += OnDeviceChange;
        private void OnDisable() => InputSystem.onDeviceChange -= OnDeviceChange;

        /// <summary>
        /// The keyboard is switched off while another window is in front, and on again afterwards. A key let go of in
        /// between was never reported, so it comes back as still held: a shield that sticks and blocks every attack.
        /// </summary>
        private void OnDeviceChange(InputDevice device, InputDeviceChange change)
        {
            if (change != InputDeviceChange.Enabled || !(device is Keyboard)) return;
            // Sent by hand, because in the editor ResetDevice only clears Unity's copy and not the system's.
            var forget = RequestResetCommand.Create();
            device.ExecuteCommand(ref forget);
            _settling = SettleFrames;
        }

        /// <summary>Lets go of every key, whatever the system believes. A key that is really down counts again at its next press.</summary>
        private void LetGoOfKeys()
        {
            _settling--;
            foreach (var device in InputSystem.devices) if (device is Keyboard && device.enabled) InputSystem.ResetDevice(device);
        }

        public void Poll(GameSim sim)
        {
            var settling = _settling > 0;
            if (settling) LetGoOfKeys();
            for (var i = 0; i < _seats.Length; i++)
            {
                var seat = _seats[i];
                if (seat == null) continue;
                if (!sim.Slots[i].Occupied) { Release(i); continue; }
                sim.SetAway(i, seat.Lost);
                if (settling && seat.Player.currentControlScheme != PadScheme) seat.Forget();
                else if (!seat.Lost) seat.Sample();
            }

            foreach (var pad in Gamepad.all)
                if ((pad.startButton.wasPressedThisFrame || pad.buttonSouth.wasPressedThisFrame) && !IsPaired(pad))
                    TryJoin(sim, PadScheme, pad);

            var kb = Keyboard.current;
            if (kb == null || settling) return;
            if (kb.spaceKey.wasPressedThisFrame && !SchemeTaken(LeftScheme)) TryJoin(sim, LeftScheme, kb);
            if (kb.periodKey.wasPressedThisFrame && !SchemeTaken(RightScheme)) TryJoin(sim, RightScheme, kb);
        }

        /// <summary>Opens or closes How to Play. Read straight from the devices, because nobody has a seat yet.</summary>
        public static bool HelpPressed()
        {
            foreach (var pad in Gamepad.all) if (pad.buttonNorth.wasPressedThisFrame) return true;
            return Keyboard.current != null && Keyboard.current.tabKey.wasPressedThisFrame;
        }

        public void Fill(PlayerCommand[] commands)
        {
            for (var i = 0; i < _seats.Length; i++)
                commands[i] = _seats[i] != null && !_seats[i].Lost ? _seats[i].Take() : default;
        }

        /// <summary>What this seat plays with, so the screen can name the right buttons. Null for an empty seat.</summary>
        public string Scheme(int slot) => _seats[slot] != null ? _seats[slot].Player.currentControlScheme : null;

        /// <summary>What is written on the jump key of this scheme, or nothing for a controller, which has a picture of its own.</summary>
        public static string JumpKey(string scheme) => scheme == LeftScheme ? "Space" : scheme == RightScheme ? "." : null;

        private void TryJoin(GameSim sim, string scheme, InputDevice device)
        {
            // A player whose controller died gets first claim on the next one, keeping their hero and score.
            var slot = -1;
            if (scheme == PadScheme)
                for (var i = 0; i < _seats.Length && slot < 0; i++) if (_seats[i] != null && _seats[i].Lost) slot = i;
            var returning = slot >= 0;
            for (var i = 0; i < _seats.Length && slot < 0; i++) if (!sim.Slots[i].Occupied && _seats[i] == null) slot = i;
            if (slot < 0) return;
            if (returning) Release(slot);

            var player = _manager.JoinPlayer(slot, -1, scheme, device);
            if (player == null) return;
            player.name = "Seat " + (slot + 1) + " (" + scheme + ")";
            player.transform.SetParent(transform, false);
            var seat = player.GetComponent<SeatInput>();
            seat.Init(player);
            _seats[slot] = seat;
            if (returning) sim.SetAway(slot, false); else sim.Join(slot);
        }

        private void Release(int i)
        {
            var seat = _seats[i];
            _seats[i] = null;
            if (seat == null) return;
            seat.gameObject.SetActive(false); // Unpairs the device now; Destroy only runs at the end of the frame.
            Destroy(seat.gameObject);
        }

        private bool IsPaired(InputDevice device)
        {
            foreach (var s in _seats)
            {
                if (s == null || s.Lost) continue;
                foreach (var d in s.Player.devices) if (d == device) return true;
            }
            return false;
        }

        private bool SchemeTaken(string scheme)
        {
            foreach (var s in _seats) if (s != null && s.Player.currentControlScheme == scheme) return true;
            return false;
        }
    }
}

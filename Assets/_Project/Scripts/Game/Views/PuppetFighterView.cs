using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// Animates a drawing with joints and inked limbs. Every pose is worked out from the game state, so the
    /// animation can never fall out of step with the rules, and any attack can be cancelled at any moment.
    /// </summary>
    public sealed class PuppetFighterView : FighterView
    {
        private static readonly int MainTexId = Shader.PropertyToID("_MainTex");
        private static readonly int ColorId = Shader.PropertyToID("_Color");
        private static readonly int FlashId = Shader.PropertyToID("_Flash");
        private static readonly int FlashColorId = Shader.PropertyToID("_FlashColor");
        private static readonly int EdgeId = Shader.PropertyToID("_Edge"), FloorYId = Shader.PropertyToID("_FloorY");
        /// <summary>The paper rim, in world units, and its place: behind every piece of its own character but in front of the swing.</summary>
        private const float Rim = 0.062f;
        private const int RimLayer = -19;

        /// <summary>What the body is doing right now, shared by every joint and limb.</summary>
        private struct Beat
        {
            public float Wind, Strike;      // 0-1: pulling back, and following through.
            public float Head, Limb, Tail;  // How much each part takes part in this attack.
            public bool Up, Moving;
            public float Speed;
        }

        /// <summary>A piece on its own layer: a claw or a tail.</summary>
        private struct Piece { public Part Part; public PuppetMesh Puppet; public MeshRenderer Renderer, Rim; public MaterialPropertyBlock Block; }

        /// <summary>For showing a hero outside a game: no ring on the floor and no meter sparkles.</summary>
        public bool HidePlayerMarks;

        /// <summary>For acting out a scene: what is added to whatever the body is doing by itself. All zero changes nothing.</summary>
        public struct Acting
        {
            /// <summary>Head down, and the whole body: leaning forward, moving forward and up, wider and taller.</summary>
            public float Nod, Tilt, Push, Hop, Wide, Tall;
            public bool EyesShut;
            /// <summary>Takes the place of the usual pose of an enemy.</summary>
            public EnemyPose? Pose;
            public Color Light;
            /// <summary>Another picture of the same body, for a face it does not usually make.</summary>
            public Texture2D Face;
        }

        public Acting Act;
        /// <summary>For somebody who is not in the rules: this rig instead of the one that belongs to its kind. Set it before Setup.</summary>
        public PuppetRig Costume;

        private GameConfig _config;
        private ArtSet _art;
        private Effects _effects;
        private PuppetRig _rig;
        private PuppetMesh _puppet;
        private InkLimb[] _limbs = new InkLimb[0];
        private Piece[] _pieces = new Piece[0];
        private AttackMoves.Act _act; // The move being acted out, or null when there is none or it is a simple one.
        private AttackPose _pose;
        private EnemyPose _foe; // Only for enemies.
        private readonly SpriteRenderer[] _stars = new SpriteRenderer[5];
        private float _glint, _splat, _fall, _floor, _level = 1f;
        private int _resisted = -1;
        private bool _boomed;
        private Transform _pivot, _bodyRoot;
        private MeshRenderer _body, _bodyRim;
        private SpriteRenderer _shadow, _ring, _swing, _swingBack, _shield;
        // One piece for each stretch of floor the attack goes over.
        private readonly SpriteRenderer[] _danger = new SpriteRenderer[6], _dangerFill = new SpriteRenderer[6];
        private readonly DangerPath _path = new DangerPath();
        private FloorMarks _marks;
        private MaterialPropertyBlock _bodyBlock, _limbBlock, _endBlock;
        private float _flash, _pop, _walk, _blinkIn = 2f, _clock, _shieldAge, _shieldHit, _dust;
        private int _hero = -1;
        /// <summary>
        /// The two ways a body turns, in degrees. A lean belongs to the side it faces, so it swings over when it turns round. A
        /// roll is a real rotation that no turn may touch, and a full circle is upright again. Kept as one angle, a finished
        /// roll would still count as 360 degrees of lean, and the next turn would whirl the whole body round twice.
        /// </summary>
        private float _lean, _spin;
        /// <summary>Both together, as the drawing itself sees them: positive leans forward.</summary>
        private float _tilt;
        /// <summary>The fastest a body may roll, in degrees a second, for when it is knocked the other way in mid-air.</summary>
        private const float FastestRoll = 2400f;
        private float _sx = 1f, _sy = 1f, _push, _hop, _roll, _face = 1f;
        private bool _posed;
        private bool _struck;
        private float _streak;
        private bool _wasAirborne;
        private FighterState _was;

        public override void Setup(GameConfig config, Fighter f, PlayerSlot slot, Effects effects)
        {
            _config = config; _art = config.art; _effects = effects;
            _bodyBlock = new MaterialPropertyBlock(); _limbBlock = new MaterialPropertyBlock(); _endBlock = new MaterialPropertyBlock();
            _clock = f.Id * 1.37f;
            _shadow = Draw.Sprite(transform, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, new Color(0.20f, 0.11f, 0.06f, 0.36f));
            _pivot = new GameObject("Pivot").transform;
            _pivot.SetParent(transform, false);
            _bodyRoot = new GameObject("Body").transform;
            _bodyRoot.SetParent(_pivot, false);
            _swing = Draw.Sprite(transform, "Swing", _art.swing, _art.cutout, 0, Color.white);
            _swingBack = Draw.Sprite(transform, "Swing Back", _art.swing, _art.cutout, 0, Color.white);
            _swing.enabled = _swingBack.enabled = false;
            if (slot != null)
            {
                _ring = Draw.Sprite(transform, "Player Ring", _art.playerRing, _art.cutout, ViewMap.ShadowOrder + 1, config.playerColors[slot.Index]);
                _shield = Draw.Sprite(transform, "Shield", _art.shield[0], _art.cutout, 0, Color.white);
                return;
            }
            for (var i = 0; i < _danger.Length; i++) { _danger[i] = Zone("Danger", 0); _dangerFill[i] = Zone("Danger Fill", 1); _danger[i].enabled = _dangerFill[i].enabled = false; }
            for (var i = 0; i < _stars.Length; i++) { _stars[i] = Draw.Sprite(transform, "Dizzy Star", _art.hitStar, _art.cutout, 0, Color.white); _stars[i].enabled = false; }
            _marks = FloorMarks.For(transform, _art, f.Def);
            Wear(Costume != null ? Costume : config.Look(f.Def.Kind).rig);
        }

        private SpriteRenderer Zone(string label, int order)
        {
            var r = Draw.Sprite(transform, label, _art.danger, _art.cutout, ViewMap.MarkerOrder + order, Color.white);
            r.drawMode = SpriteDrawMode.Sliced;
            return r;
        }

        private void Wear(PuppetRig rig)
        {
            if (rig == null || rig.texture == null)
            {
                // One loud message and a stand-in beats an error on every frame.
                Debug.LogError("A character has no rig or its rig has no texture. Run Pencil Case > Set Up Project.", this);
                foreach (var h in _config.heroes) if (h.rig != null && h.rig.texture != null) { rig = h.rig; break; }
            }
            Strip();
            _rig = rig;
            var canvas = new Vector2(rig.texture.width, rig.texture.height);
            _puppet = new PuppetMesh(canvas, rig.texture, rig.bones);
            if (_body == null)
            {
                _body = _bodyRoot.gameObject.AddComponent<MeshRenderer>();
                _bodyRoot.gameObject.AddComponent<MeshFilter>();
                _body.sharedMaterial = _art.puppet; _body.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            _bodyRoot.GetComponent<MeshFilter>().sharedMesh = _puppet.Mesh;
            if (_bodyRim != null) Destroy(_bodyRim.gameObject);
            _bodyRim = CutOut(_bodyRoot, _puppet.RimMesh);
            _limbs = new InkLimb[rig.limbs.Length];
            for (var i = 0; i < _limbs.Length; i++) _limbs[i] = new InkLimb(_pivot, rig.limbs[i], _art);
            _pieces = new Piece[rig.parts.Length];
            for (var i = 0; i < _pieces.Length; i++)
            {
                var part = rig.parts[i];
                var go = new GameObject(part.name);
                go.transform.SetParent(_bodyRoot, false);
                var puppet = new PuppetMesh(canvas, part.texture, part.bones, part);
                go.AddComponent<MeshFilter>().sharedMesh = puppet.Mesh;
                var r = go.AddComponent<MeshRenderer>();
                r.sharedMaterial = _art.puppet; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                _pieces[i] = new Piece { Part = part, Puppet = puppet, Renderer = r, Rim = CutOut(go.transform, puppet.RimMesh), Block = new MaterialPropertyBlock() };
            }
        }

        /// <summary>The same shape once more in white paper, a little larger. It lies behind the whole character and throws its shadow.</summary>
        private MeshRenderer CutOut(Transform piece, Mesh mesh)
        {
            var go = new GameObject("Rim");
            go.transform.SetParent(piece, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = _art.diorama.edge; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
            return r;
        }

        private void Strip()
        {
            _puppet?.Dispose();
            foreach (var l in _limbs) l.Dispose();
            foreach (var p in _pieces) { p.Puppet.Dispose(); if (p.Renderer != null) Destroy(p.Renderer.gameObject); }
        }

        private void OnDestroy() => Strip();

        /// <summary>Where in the world a pixel of one of its parts is right now, for putting something into its hand.</summary>
        public Vector3 Spot(BoneRole part, Vector2 px)
        {
            foreach (var p in _pieces) if (p.Part.bones.Length > 0 && p.Part.bones[0].role == part) return p.Renderer.transform.TransformPoint(p.Puppet.Carry(px));
            return _bodyRoot.TransformPoint(_puppet.Carry(px));
        }

        public override void OnHit() { if (_resisted == Time.frameCount) return; _flash = 1f; _pop = 1f; }
        /// <summary>A white flash and a shudder on the spot: the hit counts, but it did not stagger it. Works whichever of the two comes first.</summary>
        public override void OnResisted() { _resisted = Time.frameCount; _flash = _pop = 0f; _glint = 1f; }
        public override void OnBlocked() { _shieldHit = 1f; }

        public override void Render(Fighter f, PlayerSlot slot, float alpha, float dt)
        {
            if (slot != null && _hero != slot.HeroIndex)
            {
                if (_hero >= 0) _pop = 1f;
                _hero = slot.HeroIndex;
                Wear(_config.heroes[_hero].rig);
            }
            if (_puppet.Target.Length != _rig.bones.Length || _limbs.Length != _rig.limbs.Length || _pieces.Length != _rig.parts.Length) Wear(_rig); // Edited while playing.
            // Hitstop freezes the animation too. That stillness is what makes a hit feel heavy.
            var live = f.Freeze > 0 ? 0f : dt;
            _clock += live;
            _flash = Mathf.MoveTowards(_flash, 0f, dt * 9f);
            _pop = Mathf.MoveTowards(_pop, 0f, dt * 6f);
            _shieldHit = Mathf.MoveTowards(_shieldHit, 0f, dt * 5f);
            _glint = Mathf.MoveTowards(_glint, 0f, dt * 8f);
            _splat = Mathf.MoveTowards(_splat, 0f, live * 5f);

            var pos = ViewMap.World(f.PrevPos, f.Pos, f.Freeze > 0 ? 1f : alpha);
            var order = ViewMap.Order(pos.z);
            // Walking up a ramp the floor rises as smoothly as the feet do. In the air, or on a step, it is where the rules say.
            _floor = f.Airborne || Mathf.Abs(f.Pos.Y - f.PrevPos.Y) > 0.12f ? Mathf.Min(f.Ground, pos.y) : pos.y;
            var ground = new Vector3(pos.x, _floor, pos.z);
            var beat = ReadBeat(f);
            if (beat.Moving) _walk += live * (1.1f + beat.Speed * 0.36f);

            if (!f.IsHero)
            {
                // A drop or a leap ends in a splat, the harder it fell the flatter.
                if (f.Airborne) _fall = Mathf.Max(0f, -f.Vel.Y); else if (_wasAirborne) { _splat = Mathf.Clamp01(_fall / 14f); _fall = 0f; }
                _foe = EnemyPose.Ease(_foe, Act.Pose ?? EnemyMoves.At(f, _clock, _walk, beat.Moving, _config.content.Tuning.BossRoarTicks), 1f - Mathf.Exp(-75f * live));
                _level = Mathf.MoveTowards(_level, _foe.Loose ? 0f : 1f, live * 8f);
            }
            PlaceBody(f, beat, pos, live, out var hop);
            PoseJoints(f, beat, _puppet, _rig.bones, null);
            _puppet.Step(live);
            for (var i = 0; i < _pieces.Length; i++)
            {
                var p = _pieces[i];
                PoseJoints(f, beat, p.Puppet, p.Part.bones, p.Part);
                p.Puppet.Step(live);
                p.Renderer.sortingOrder = order + Layer(i); p.Rim.sortingOrder = order + RimLayer;
                if (!f.IsHero) Hang(p);
            }
            PoseLimbs(f, beat, order, live);
            _body.sortingOrder = order; _bodyRim.sortingOrder = order + RimLayer;

            var shade = Mathf.Lerp(1f, 0.55f, Mathf.Clamp01((pos.y + hop - _floor) / 4f));
            _shadow.transform.SetPositionAndRotation(f.IsHero ? ground : ground + new Vector3(_push * _face, 0f, 0f), ViewMap.Flat); // Enemies throw themselves a long way forward.
            Draw.Size(_shadow, f.BodyHalf.X * 4.2f * shade, f.BodyHalf.X * 2.6f * shade);

            Paint(f, slot);
            DrawSwing(f, pos, order, live);
            if (slot != null) DrawHeroExtras(f, slot, ground, pos, order, dt); else { DrawDanger(f); _marks?.Render(f, Sim, pos, _floor); DrawStars(f, order); }
            KickDust(f, ground, live);
        }

        // ---- What is happening ----

        private Beat ReadBeat(Fighter f)
        {
            var b = new Beat { Speed = Mathf.Abs(f.Vel.X) + Mathf.Abs(f.Vel.Z) * 0.8f };
            b.Moving = f.State == FighterState.Free && !f.Airborne && b.Speed > 0.25f;
            _act = null; _pose = default;
            if (f.State != FighterState.Attack || f.Move == null) return b;

            var first = f.Move.Hits[0]; var last = f.Move.Hits[f.Move.Hits.Length - 1];
            if (f.MoveTime < first.From) { var t = f.MoveTime / first.From; b.Wind = 1f - (1f - t) * (1f - t); }
            else b.Strike = 1f - Mathf.SmoothStep(0f, 1f, (f.MoveTime - last.To) / Mathf.Max(1f, f.Move.Duration - last.To));
            _act = AttackMoves.Find(_rig.attackStyle, f.Move.Id);
            if (_act != null)
            {
                // The move itself says what the weapon does. This only keeps arms, wings and other tails joining in.
                _pose = _act.At(f.Move, f.MoveTime);
                b.Up = _act.Slash == Slash.Up; b.Limb = b.Head = 0.6f; b.Tail = 0.4f;
                return b;
            }
            switch (f.Move.Id)
            {
                case MoveId.Jab1: b.Head = 1f; break;
                case MoveId.Jab2: b.Limb = 1f; b.Head = 0.35f; break;
                case MoveId.Hook: b.Head = 0.6f; b.Tail = 0.8f; break;
                case MoveId.Finisher: b.Head = 1.3f; b.Limb = 1f; b.Tail = 1.2f; break;
                case MoveId.Launcher: b.Head = 1.3f; b.Up = true; b.Limb = 0.5f; break;
                case MoveId.Sweep: b.Tail = 1.3f; b.Limb = 0.6f; break;
                case MoveId.DashAttack: b.Head = 1.1f; b.Limb = 0.4f; break;
                case MoveId.Air1: b.Limb = 1f; break;
                case MoveId.Air2: b.Head = 1f; break;
                case MoveId.Air3: b.Limb = 1.2f; b.Tail = 1f; break;
                case MoveId.Dive: b.Limb = 1f; b.Head = 0.5f; break;
                default: b.Head = b.Limb = 1f; break;
            }
            return b;
        }

        // ---- The whole body ----

        /// <summary>Four-legged heroes roll onto their backs with their feet in the air. The rest topple over.</summary>
        private bool OnBack => _rig.style == MoveStyle.Hero && _rig.attackStyle != AttackStyle.Tail;

        /// <summary>
        /// Width while turning round. Only a slight squeeze: players reverse constantly, and going edge-on every time
        /// makes the hero flicker into a thin sliver.
        /// </summary>
        private static float Turn(float face) => (face < 0f ? -1f : 1f) * Mathf.Lerp(0.85f, 1f, Mathf.Abs(face));

        private void PlaceBody(Fighter f, in Beat beat, Vector3 pos, float live, out float hop)
        {
            float tilt = 0f, sx = 1f, sy = 1f, push = 0f; hop = 0f;
            var tumbling = false;
            switch (f.State)
            {
                case FighterState.Free:
                    if (f.Airborne)
                    {
                        var stretch = Mathf.Clamp(f.Vel.Y * 0.012f, -0.1f, 0.14f);
                        sy = 1f + stretch; sx = 1f - stretch; tilt = Mathf.Clamp(-f.Vel.Y * 0.8f, -8f, 10f);
                    }
                    else if (beat.Moving)
                    {
                        var step = Mathf.Abs(Mathf.Sin(_walk * Mathf.PI * 2f));
                        hop = step * (_rig.style == MoveStyle.Hopper ? 0.28f : _rig.style == MoveStyle.Skater ? 0.02f : 0.1f);
                        sy = 1f + (step - 0.5f) * 0.05f; sx = 2f - sy; tilt = _rig.style == MoveStyle.Hero ? 2f : 8f;
                    }
                    else { sy = 1f + Mathf.Sin(_clock * 2.6f) * 0.018f; sx = 2f - sy; }
                    if (f.IsHero && !f.Airborne && Sim != null && Sim.Level.Dance && Sim.Stage.Phase == StagePhase.Cleared)
                    {
                        // The boss is beaten: everybody dances, and the potato and the kiwi hop the highest, for this was their kitchen.
                        var beatOf = Mathf.Abs(Mathf.Sin(_clock * 8f)); hop = beatOf * (_hero >= 2 ? 0.55f : 0.32f);
                        tilt = Mathf.Sin(_clock * 8f) * 13f; sy = 0.93f + 0.12f * beatOf; sx = 2f - sy;
                    }
                    break;

                case FighterState.Attack:
                    PlaceAttack(f, beat, ref tilt, ref sx, ref sy, ref push, ref hop);
                    if (_pose.Roll > 0f) { tilt = _pose.Roll; tumbling = true; }
                    break;
                case FighterState.Dodge: tilt = Mathf.Clamp01(f.StateTicks / 20f) * 360f; sx = sy = 0.84f; tumbling = true; break;
                case FighterState.Block: sy = 0.9f - _shieldHit * 0.08f; sx = 2f - sy; push = -0.12f * _shieldHit; break;
                case FighterState.Hitstun: tilt = -15f; sx = 0.94f; break;
                case FighterState.Launched: tilt = -f.StateTicks * 11f; tumbling = true; break;
                case FighterState.Knockdown:
                case FighterState.Downed: tilt = OnBack ? -172f : -88f; sy = 0.94f; tumbling = true; break;
                case FighterState.Dead: tilt = -Mathf.Min(f.StateTicks * 14f, 270f); tumbling = true; break;
                case FighterState.Tired: sy = 0.86f + Mathf.Sin(_clock * 8f) * 0.035f; sx = 2f - sy; tilt = 6f; break;
                case FighterState.Ultimate:
                    sx = sy = f.UltimateFired ? 1.28f : 1f + Mathf.PingPong(f.StateTicks * 0.05f, 0.22f);
                    hop = Mathf.Min(1.1f, f.StateTicks * 0.03f) * (f.StateTicks > 55 ? (70 - f.StateTicks) / 15f : 1f);
                    break;
            }
            if (!f.IsHero)
            {
                if (_foe.Body) { tilt = _foe.Tilt; push = _foe.Push; hop = _foe.Hop; sx = 1f + _foe.Wide; sy = 1f + _foe.Tall; }
                if (_foe.Roll > 0f) { tilt = _foe.Roll; tumbling = true; }
                var flat = f.State == FighterState.Attack ? 0f : _splat * 0.34f; // An attack squashes it on its own.
                sy -= flat; sx += flat * 0.8f;
            }
            tilt += Act.Tilt; push += Act.Push; hop += Act.Hop; sx += Act.Wide; sy += Act.Tall;
            // The whole body eases from pose to pose. Attacks change pose every few ticks, so a hard cut would jerk.
            if (!_posed) { _posed = true; _lean = tumbling ? 0f : tilt; _spin = tumbling ? -tilt * f.Facing : 0f; _sx = sx; _sy = sy; _push = push; _hop = hop; _roll = tumbling ? 1f : 0f; _face = f.Facing; }
            var ease = 1f - Mathf.Exp(-26f * live); var quick = 1f - Mathf.Exp(-40f * live);
            _lean = Mathf.Lerp(_lean, tumbling ? 0f : tilt, ease);
            var most = FastestRoll * live;
            _spin = Mathf.Repeat(_spin + Mathf.Clamp(Mathf.DeltaAngle(_spin, tumbling ? -tilt * f.Facing : 0f) * ease, -most, most), 360f);
            _sx = Mathf.Lerp(_sx, sx, quick); _sy = Mathf.Lerp(_sy, sy, quick);
            _push = Mathf.Lerp(_push, push, quick); _hop = Mathf.Lerp(_hop, hop, quick);
            _roll = Mathf.Lerp(_roll, tumbling ? 1f : 0f, ease);
            hop = _hop;
            // The lean swings over smoothly while the drawing flips halfway through, hidden by a slight squeeze.
            _face = Mathf.MoveTowards(_face, f.Facing, live * 21f);
            var width = Turn(_face);

            var shake = f.Freeze > 0 && (f.State == FighterState.Hitstun || f.State == FighterState.Launched) ? Mathf.Sin(Time.time * 90f) * 0.07f : Mathf.Sin(_glint * 14f) * _glint * 0.13f;
            var turned = _spin - _lean * _face;
            _tilt = _face < 0f ? turned : -turned;
            _pivot.SetPositionAndRotation(pos + new Vector3(_push * _face + shake, hop, 0f), ViewMap.Upright * Quaternion.Euler(0, 0, turned));
            // Rolls and tumbles turn around the middle; leaning turns around the feet.
            var mid = _rig.lift + _rig.artHeight * 0.45f;
            var lying = f.State == FighterState.Knockdown || f.State == FighterState.Downed || f.State == FighterState.Dead;
            // Enemies are mostly round, and a ball lying on its side is as high as one standing up. Only slim ones sink down.
            var sink = f.IsHero ? 0.12f : Mathf.Clamp(0.47f - 0.5f * _rig.texture.width / _rig.texture.height, 0f, 0.12f);
            var low = lying ? _rig.artHeight * (OnBack && f.State != FighterState.Dead ? 0.02f : sink) : 0f;
            _pivot.position += (ViewMap.Upright * Vector3.up * (mid - low) - _pivot.rotation * Vector3.up * mid) * _roll;
            var bump = 1f + _pop * 0.1f;
            _pivot.localScale = new Vector3(_sx * bump * width, _sy * bump, 1f); // Everything inside faces right.
            var k = _rig.artHeight / _rig.texture.height;
            _bodyRoot.localPosition = new Vector3(_rig.shift, _rig.lift, 0);
            _bodyRoot.localScale = new Vector3(_rig.artFacesLeft ? -k : k, k, 1f);
        }

        private void PlaceAttack(Fighter f, in Beat beat, ref float tilt, ref float sx, ref float sy, ref float push, ref float hop)
        {
            var id = f.Move.Id;
            if (_act != null)
            {
                tilt = _pose.Tilt; push = _pose.Push; hop = _pose.Hop;
                sx = 1f + _pose.Squash; sy = 1f - _pose.Squash;
                return;
            }
            // Quick jabs stay small and tidy; the big hits get the big movement.
            var force = id == MoveId.Jab1 || id == MoveId.Jab2 || id == MoveId.Air1 || id == MoveId.Air2 ? 0.5f : id == MoveId.Hook ? 0.75f : 1f;
            tilt = (-8f * beat.Wind + (beat.Up ? -18f : 12f) * beat.Strike) * force;
            push = -0.1f * beat.Wind + 0.3f * beat.Strike;
            sx = 1f + 0.05f * beat.Wind + 0.12f * beat.Strike; sy = 1f - 0.09f * beat.Wind - 0.05f * beat.Strike;
            if (id == MoveId.Dive) tilt = 34f;
        }

        // ---- Joints inside the drawing. Angles are for art facing left: positive turns the head down, a leg back. ----

        private void PoseJoints(Fighter f, in Beat beat, PuppetMesh puppet, Bone[] bones, Part part)
        {
            var middle = _rig.texture.width * 0.5f; var way = _rig.artFacesLeft ? 1f : -1f;
            for (var i = 0; i < bones.Length; i++)
            {
                var b = bones[i];
                var front = (b.pivot.x - middle) * way < 0f;
                var stretch = 1f;
                var a = 0f;
                puppet.Drive[i] = 0f;
                if (_act != null && Strike(b, part, i, puppet)) continue;
                switch (b.role)
                {
                    case BoneRole.Head: a = Head(f, beat) + Act.Nod; stretch = 1f + 0.08f * beat.Strike * beat.Head; break;
                    case BoneRole.Front: a = Head(f, beat) * 0.55f + Act.Nod * 0.6f; break;
                    case BoneRole.Leg: a = Leg(f, beat, b, front); if (front) stretch = 1f + 0.18f * beat.Strike * beat.Limb; break;
                    case BoneRole.Arm: a = Arm(f, beat, b, front); if (front) stretch = 1f + 0.55f * beat.Strike * Mathf.Max(beat.Limb, beat.Head * 0.8f); break;
                    case BoneRole.Wing:
                        if (f.IsHero) { a = Wing(f, beat); break; }
                        a = b.pivot.x < middle ? -_foe.Wing * way : _foe.Wing * way; puppet.Drive[i] = Eased; break; // One on each side, beating together.
                    case BoneRole.Tail: a = Lying(f) ? 42f : Tail(f, beat, 0f); stretch = Lying(f) ? 1.25f : 1f + 0.08f * beat.Strike * beat.Tail; break;
                    case BoneRole.TailTip: a = Lying(f) ? 0f : Tail(f, beat, -0.9f) * 0.7f; break;
                    case BoneRole.Ear: a = b.pivot.x < middle ? _foe.Ear * way : -_foe.Ear * way; break; // Both fold outwards.
                    case BoneRole.Hat: a = _foe.Hat; break;
                    case BoneRole.Hand: a = _foe.Hand; break; // It is on the trailing side, so up is the other way round.
                    // These have been eased already. The board stays on the floor, whichever way the body leans.
                    case BoneRole.Board: a = _foe.Board - Level() * _level; puppet.Drive[i] = Eased; break;
                    case BoneRole.Reach: a = -_foe.Arm; stretch = 1f + _foe.Reach; puppet.Drive[i] = Eased; break;
                    case BoneRole.Held: a = -_foe.Wrist; puppet.Drive[i] = Eased; break;
                }
                puppet.Target[i] = a * b.gain * way;
                puppet.Stretch[i] = stretch;
            }
            var armed = Armed(part);
            puppet.Around = armed ? Mathf.Cos(_pose.Round * Mathf.PI) : 1f;
            // The far paw starts from behind the chest, so its shoulder has less room to move.
            puppet.Slide = !armed ? Vector2.zero : part.off ? _pose.Root * 0.4f : _pose.Root;
        }

        private const float Eased = 5000f;

        /// <summary>How far the board has to turn to lie flat. More than the body leans, because the body is squashed as well.</summary>
        private float Level() => Mathf.Atan2(Mathf.Sin(_tilt * Mathf.Deg2Rad) * _sx, Mathf.Cos(_tilt * Mathf.Deg2Rad) * _sy) * Mathf.Rad2Deg;

        /// <summary>Moves a hat, an arm or whatever it holds as a whole. Their joints only turn them.</summary>
        private void Hang(Piece p)
        {
            var at = p.Renderer.transform; var joint = p.Part.bones[0];
            Vector2 Spot(Vector2 px) => new Vector2(px.x - _rig.texture.width * 0.5f, _rig.texture.height - px.y);
            if (joint.role == BoneRole.Brow) { at.localPosition = new Vector3(0f, _foe.Brow, 0f); return; }
            if (joint.role == BoneRole.Hat) { at.localPosition = new Vector3(0f, _foe.HatUp, 0f); return; }
            if (joint.role != BoneRole.Reach && joint.role != BoneRole.Held) return;
            // Going round the front of the body it gets shorter but bigger, like something swung toward the camera. Never a stub.
            var turn = Mathf.Cos(_foe.Round * Mathf.PI); var side = turn < 0f ? Mathf.Min(turn, -0.55f) : Mathf.Max(turn, 0.55f);
            var near = 1f + 0.4f * (1f - Mathf.Abs(turn));
            var grip = Spot(joint.pivot); var to = grip;
            if (joint.role == BoneRole.Held)
            {
                var hub = Spot(p.Part.hub); var a = (_rig.artFacesLeft ? -_foe.Arm : _foe.Arm) * Mathf.Deg2Rad; var arm = (grip - hub) * (1f + _foe.Reach);
                to = hub + new Vector2((arm.x * Mathf.Cos(a) - arm.y * Mathf.Sin(a)) * turn, arm.x * Mathf.Sin(a) + arm.y * Mathf.Cos(a));
            }
            else side = turn; // The arm itself is behind the body by then.
            at.localScale = new Vector3(side * near, near, 1f);
            at.localPosition = new Vector3(to.x - grip.x * side * near, to.y - grip.y * near + _foe.Raise, 0f);
        }

        /// <summary>Parts are listed from back to front. Those behind the body leave room for a streak between them.</summary>
        private int Layer(int piece)
        {
            if (!_pieces[piece].Part.behind) return piece + 1;
            // Counted from the last one behind the body. With many in front as well, the first would otherwise end up behind its own rim.
            var last = _pieces.Length - 1;
            while (!_pieces[last].Part.behind) last--;
            return (piece - last - 1) * 3;
        }

        /// <summary>
        /// Streaks usually go behind the attacker, so faces stay readable. Claw marks are thin enough to go on top, and the
        /// kiwi's fire and ice goes right in front of its tail but still behind its body.
        /// </summary>
        private int StreakLayer()
        {
            if (_rig.swingInFront) return 8;
            if (_rig.attackStyle == AttackStyle.Tail)
                for (var i = 0; i < _pieces.Length; i++) if (_pieces[i].Part.weapon) return Layer(i) + 2;
            return -20;
        }

        private float Weapon(Part part) => part.off ? _pose.Off : _pose.Weapon;

        /// <summary>True while this part is a weapon and the move being acted out swings it.</summary>
        private bool Armed(Part part) => part != null && part.weapon && _act != null && _act.Swings(part.off);

        /// <summary>Poses the joints this hero fights with. False leaves the joint to join in as usual.</summary>
        private bool Strike(Bone b, Part part, int index, PuppetMesh puppet)
        {
            float angle, stretch = 1f;
            if (part != null && part.weapon)
            {
                if (!Armed(part)) return false;
                angle = index == 0 ? Weapon(part) : _pose.Curl;
                if (index == 0) stretch = 1f + _pose.Reach;
            }
            else if (b.role == BoneRole.Head || b.role == BoneRole.Front) angle = _pose.Head;
            else if (b.role == BoneRole.Horn) { angle = 0f; stretch = 1f + _pose.Reach; }
            else if (b.role == BoneRole.Leg && b.pivot.x < _rig.texture.width * 0.5f && _rig.attackStyle != AttackStyle.Tail) angle = _pose.Kick * (b.phase < 0.25f ? 1f : 0.7f);
            else return false;
            puppet.Target[index] = angle; puppet.Stretch[index] = stretch; puppet.Drive[index] = 75f;
            return true;
        }

        /// <summary>Flat on its back, the kiwi tucks its tail up behind its head. Left behind, it would hang through the floor.</summary>
        private bool Lying(Fighter f) => _rig.attackStyle == AttackStyle.Tail && (f.State == FighterState.Downed || f.State == FighterState.Knockdown);

        private float Cycle(float phase) => Mathf.Sin((_walk + phase) * Mathf.PI * 2f);

        private float Head(Fighter f, in Beat beat)
        {
            switch (f.State)
            {
                case FighterState.Attack: return (beat.Up ? 1f : -1f) * 16f * beat.Wind + (beat.Up ? -1.2f : 1f) * _rig.headStrike * beat.Strike * beat.Head;
                case FighterState.Block: return 13f;
                case FighterState.Hitstun: case FighterState.Launched: return -20f;
                case FighterState.Downed: case FighterState.Knockdown: return 12f;
                case FighterState.Ultimate: return -20f + Mathf.Sin(_clock * 40f) * 4f;
                case FighterState.Dodge: return 22f;
            }
            if (f.Airborne) return Mathf.Clamp(-f.Vel.Y * 1.2f, -12f, 10f);
            return beat.Moving ? Mathf.Sin(_walk * Mathf.PI * 4f) * 5f : Mathf.Sin(_clock * 2.6f) * 2.5f;
        }

        private float Leg(Fighter f, in Beat beat, Bone b, bool front)
        {
            var side = front ? -1f : 1f; // Front legs reach forward, back legs push back.
            if (_foe.Body) return side * _foe.Step + _foe.Trail;
            switch (f.State)
            {
                case FighterState.Attack:
                    if (!front) return 12f * (beat.Wind + beat.Strike);
                    return b.phase < 0.25f ? 16f * beat.Wind * beat.Limb - _rig.limbStrike * beat.Strike * beat.Limb : -9f * beat.Strike;
                case FighterState.Block: return 13f * side;
                case FighterState.Dodge: return -46f * side;
                case FighterState.Hitstun: case FighterState.Launched: return 24f * side + Mathf.Sin(_clock * 30f + b.phase * 6f) * 8f;
                case FighterState.Knockdown: case FighterState.Downed: return 10f * side + Mathf.Sin(_clock * 3f + b.phase * 6f) * 7f;
                case FighterState.Ultimate: return 26f * side;
            }
            if (f.Airborne) return f.Vel.Y > 0f ? 32f * side : 14f * side;
            return beat.Moving ? Cycle(b.phase) * _rig.legSwing : 0f;
        }

        private float Arm(Fighter f, in Beat beat, Bone b, bool front)
        {
            var up = front ? -1f : 1f; // Which way lifts this arm.
            switch (f.State)
            {
                case FighterState.Attack:
                    var share = Mathf.Max(beat.Limb, beat.Head * 0.8f);
                    return front ? -up * 26f * beat.Wind * share + up * (beat.Up ? 70f : 18f) * beat.Strike * share : up * (34f * beat.Wind - 24f * beat.Strike) * share;
                case FighterState.Block: return up * 48f;
                case FighterState.Hitstun: case FighterState.Launched: return up * (40f + Mathf.Sin(_clock * 34f + b.phase * 6f) * 14f);
                case FighterState.Ultimate: return up * (60f + Mathf.Sin(_clock * 30f) * 8f);
                case FighterState.Downed: case FighterState.Knockdown: return up * -20f;
            }
            if (f.Airborne) return up * (f.Vel.Y > 0f ? 38f : 20f + Mathf.Sin(_clock * 26f) * 12f);
            return beat.Moving ? Cycle(b.phase) * 26f : up * (Mathf.Sin(_clock * 2.6f) * 5f);
        }

        private float Wing(Fighter f, in Beat beat)
        {
            if (f.State == FighterState.Ultimate) return Mathf.Sin(_clock * 46f) * 34f;
            if (f.Airborne) return Mathf.Sin(_clock * (f.Vel.Y > 0f ? 40f : 26f)) * 26f + 8f;
            if (f.State == FighterState.Attack) return -14f * beat.Wind + 24f * beat.Strike;
            return beat.Moving ? Mathf.Sin(_walk * Mathf.PI * 4f) * 11f : Mathf.Sin(_clock * 2.6f) * 4f;
        }

        private float Tail(Fighter f, in Beat beat, float lag)
        {
            switch (f.State)
            {
                case FighterState.Attack:
                    var whip = f.Move.Id == MoveId.Sweep ? -0.45f : 1f; // A sweep goes low, everything else over the top.
                    return -16f * beat.Wind + _rig.tailStrike * whip * beat.Strike * beat.Tail;
                case FighterState.Block: return 12f;
                case FighterState.Hitstun: case FighterState.Launched: return 22f;
                case FighterState.Downed: case FighterState.Knockdown: return -14f;
                case FighterState.Ultimate: return 14f + Mathf.Sin(_clock * 34f + lag) * 12f;
                case FighterState.Dodge: return 30f;
            }
            if (f.Airborne) return Mathf.Clamp(-f.Vel.Y * 2.2f, -20f, 20f);
            return beat.Moving ? 4f + Mathf.Sin(_walk * Mathf.PI * 2f + lag) * 9f : Mathf.Sin(_clock * 2f + lag) * 6f;
        }

        // ---- Inked arms and legs. X is forward, Y is up from the ground. ----

        private void PoseLimbs(Fighter f, in Beat beat, int order, float dt)
        {
            for (var i = 0; i < _limbs.Length; i++)
            {
                var l = _rig.limbs[i];
                var target = l.rest; var angle = 0f; var size = 1f; var speed = 26f;
                if (l.leg) LegTarget(f, beat, l, ref target, ref angle); else ArmTarget(f, beat, l, ref target, ref angle, ref size, ref speed);
                _limbs[i].Place(l.anchor, target, angle, size, order, dt, speed);
            }
        }

        private void LegTarget(Fighter f, in Beat beat, Limb l, ref Vector2 to, ref float angle)
        {
            var charging = f.State == FighterState.Attack && f.Move.Id == MoveId.BossCharge && beat.Strike > 0.4f;
            if (beat.Moving || charging)
            {
                var c = (charging ? _clock * 4f : _walk) + l.phase;
                var swing = Mathf.Sin(c * Mathf.PI * 2f); var lift = Mathf.Max(0f, Mathf.Cos(c * Mathf.PI * 2f));
                to += new Vector2(swing * l.length * 0.55f, lift * l.length * 0.4f);
                angle = -lift * 28f - Mathf.Min(0f, swing) * -30f;
                return;
            }
            switch (f.State)
            {
                case FighterState.Hitstun:
                case FighterState.Launched:
                case FighterState.Dead:
                    to += new Vector2(Mathf.Sin(_clock * 26f + l.phase * 6.28f) * 0.18f, 0.08f); angle = 25f; break;
                case FighterState.Tired: to.x *= 1.35f; break;
                case FighterState.Attack:
                    if (f.Move.Id == MoveId.BruteSmash || f.Move.Id == MoveId.BossSlam)
                    {
                        var t = f.MoveTime / f.Move.Hits[0].From;
                        if (t > 0.6f && t < 1f) { to = Vector2.Lerp(l.anchor, to, 0.6f); angle = -20f; } else to.x *= 1.25f;
                    }
                    else to.x += (l.far ? 0.22f : -0.2f) * (beat.Wind + beat.Strike);
                    break;
            }
        }

        private void ArmTarget(Fighter f, in Beat beat, Limb l, ref Vector2 to, ref float angle, ref float size, ref float speed)
        {
            var a = l.anchor; var r = l.length;
            switch (f.State)
            {
                case FighterState.Attack:
                    speed = 45f;
                    if (f.Move.Id == MoveId.BossSlam)
                    {
                        var high = f.MoveTime < f.Move.Hits[0].From;
                        to = high ? a + new Vector2(l.rest.x > a.x ? 0.35f : -0.35f, r * Mathf.Lerp(0.3f, 1.05f, beat.Wind)) : a + new Vector2((l.rest.x > a.x ? 0.75f : -0.75f) * r, -r * 0.7f);
                        angle = (high ? 170f : 0f) * (l.rest.x > a.x ? 1f : -1f); size = high ? 1f + 0.35f * beat.Wind : 1.35f;
                        return;
                    }
                    if (f.Move.Id == MoveId.BossCharge)
                    {
                        to = beat.Wind > 0f || !l.far ? a + new Vector2(-r * 0.75f, 0.25f) : a + new Vector2(r * 0.95f, Mathf.Sin(_clock * 40f + l.phase * 6f) * 0.2f);
                        angle = beat.Wind > 0f || !l.far ? 0f : 80f; size = 1.2f;
                        return;
                    }
                    if (!l.far) { to = a + new Vector2(-0.3f, -0.05f); return; } // The back arm keeps guard.
                    // The punching fist swells as a warning, then shoots forward.
                    to = beat.Wind > 0f ? a + new Vector2(-r * 0.7f, 0.18f + 0.25f * beat.Wind) : Vector2.Lerp(l.rest, a + new Vector2(r * 1.15f, 0.02f), beat.Strike);
                    size = 1f + 0.5f * beat.Wind + 0.35f * beat.Strike;
                    return;
                case FighterState.Hitstun:
                case FighterState.Launched:
                case FighterState.Dead:
                    to = a + new Vector2((l.rest.x > a.x ? 0.4f : -0.4f) * r, r * (0.7f + Mathf.Sin(_clock * 30f + l.phase * 6f) * 0.15f)); angle = 150f; return;
                case FighterState.Knockdown: to = a + new Vector2(0f, r * 0.9f); return;
                case FighterState.Tired: to = a + new Vector2((l.rest.x > a.x ? 0.15f : -0.15f), -r * 0.95f); return;
            }
            if (beat.Moving)
            {
                var s = Mathf.Sin((_walk + l.phase) * Mathf.PI * 2f);
                to += _rig.style == MoveStyle.Runner ? new Vector2(s * r * 0.6f, Mathf.Abs(s) * 0.12f) : new Vector2(s * r * 0.2f, s * 0.12f);
            }
            else to += new Vector2(Mathf.Sin(_clock * 2.2f + l.phase * 6f) * 0.05f, Mathf.Sin(_clock * 2.6f + l.phase * 6f) * 0.07f);
        }

        // ---- Paint, swings and markers ----

        private void Paint(Fighter f, PlayerSlot slot)
        {
            var c = _rig.tint; var safe = 0f;
            if (f.State == FighterState.Downed) c *= new Color(0.72f, 0.72f, 0.78f);
            else if (f.State == FighterState.Dead) c.a = Mathf.Clamp01(1f - (f.StateTicks - 20f) / 25f);
            else if (f.State == FighterState.Tired) c *= new Color(0.8f, 0.86f, 1f);
            // At the back of the belt the lens sees a little past the spot where they start, so they fade in there.
            else if (f.Entering && Sim != null) c.a = Mathf.Clamp01((Sim.Tuning.HalfWidth + 1.15f - Mathf.Abs(f.Pos.X - Sim.Stage.CameraX)) / 0.6f);
            if (slot != null && slot.Away) c.a = 0.35f;
            else if (f.IsHero && f.Invuln > 0 && f.State != FighterState.Dodge && f.State != FighterState.Launched && (f.Invuln / 4) % 2 == 0) safe = 0.45f; // Blinks brighter, never see-through.

            var flashColor = Color.white;
            var flash = Mathf.Max(safe, _flash * (f.Armored ? 0.3f : 0.6f)); // The boss is hit constantly, so it only glints.
            // Somebody who blasts more than once warns before each of them.
            var again = f.State == FighterState.Attack && !f.IsHero && f.Move.ThrowGap > 0 && f.MoveTime < f.Move.Hits[0].From + (f.Move.ThrowCount - 1) * f.Move.ThrowGap;
            if (f.Telegraphing || again)
            {
                var near = f.Telegraphing ? f.MoveTime / f.Move.Hits[0].From : Mathf.Repeat((f.MoveTime - f.Move.Hits[0].From) / f.Move.ThrowGap, 1f);
                // Flickers while a hit can still stop it, and burns steadily once it can not.
                var sure = f.Move.CommitFrom > 0f && f.MoveTime >= f.Move.CommitFrom;
                var glow = sure ? 0.46f + 0.05f * Mathf.Sin(f.MoveTime * 0.9f) : 0.08f + 0.4f * near * Mathf.Abs(Mathf.Sin(f.MoveTime * 0.35f));
                if (_flash <= 0f && glow > flash) flashColor = new Color(1f, 0.22f, 0.18f);
                flash = Mathf.Max(flash, glow);
            }
            else if (f.State == FighterState.Roar)
            {
                flashColor = new Color(0.95f, 0.12f, 0.35f);
                flash = Mathf.Max(flash, 0.22f + 0.22f * Mathf.Sin(f.StateTicks * 0.5f));
            }
            else if (f.Enraged && flash < 0.1f && f.State != FighterState.Tired) { flashColor = new Color(0.95f, 0.12f, 0.35f); flash = 0.1f; }
            // Over the red of a wind-up too, or hits on somebody who swings straight through them would not show. The red is back at once.
            if (_glint > 0f) { flash = Mathf.Max(flash, _glint * 0.8f); flashColor = Color.Lerp(flashColor, Color.white, _glint * 2f); }

            if (Act.Light.a > flash) { flash = Act.Light.a; flashColor = Act.Light; }
            _blinkIn -= Time.deltaTime;
            if (_blinkIn < -0.12f) _blinkIn = Random.Range(2f, 5f);
            var shut = _blinkIn < 0f || Act.EyesShut || f.State == FighterState.Hitstun || f.State == FighterState.Launched || f.State == FighterState.Knockdown || f.State == FighterState.Downed || f.State == FighterState.Tired;
            Fill(_bodyBlock, shut && _rig.blink != null && Act.Face == null ? _rig.blink : Act.Face != null ? Act.Face : _rig.texture, c, flash, flashColor);
            // As wide in the room for everybody, whatever the size of the drawing.
            var rim = Mathf.Min(PuppetMesh.Margin * 0.95f, Rim * _rig.texture.height / _rig.artHeight);
            _bodyBlock.SetFloat(EdgeId, rim);
            _bodyBlock.SetFloat(FloorYId, _floor);
            _body.SetPropertyBlock(_bodyBlock); _bodyRim.SetPropertyBlock(_bodyBlock);
            foreach (var p in _pieces)
            {
                Fill(p.Block, p.Part.striking != null && (_foe.Empty || Armed(p.Part) && (f.MoveTime < f.Move.Hits[0].To || Mathf.Abs(Weapon(p.Part)) > 6f)) ? p.Part.striking : p.Part.texture, c, flash, flashColor);
                p.Block.SetFloat(EdgeId, rim);
                p.Block.SetFloat(FloorYId, _floor);
                p.Renderer.SetPropertyBlock(p.Block); p.Rim.SetPropertyBlock(p.Block);
            }
            if (_limbs.Length == 0) return;
            var ink = Color.white; ink.a = c.a;
            Fill(_limbBlock, _art.limb, ink, flash, flashColor);
            _endBlock.SetFloat(FlashId, flash); _endBlock.SetColor(FlashColorId, flashColor);
            foreach (var l in _limbs) l.Paint(_limbBlock, _endBlock, ink);
        }

        private static void Fill(MaterialPropertyBlock b, Texture t, Color c, float flash, Color flashColor)
        {
            b.SetTexture(MainTexId, t); b.SetColor(ColorId, c); b.SetFloat(FlashId, flash); b.SetColor(FlashColorId, flashColor);
        }

        private void DrawSwing(Fighter f, Vector3 pos, int order, float dt)
        {
            HitDef live = null;
            if (f.State == FighterState.Attack) foreach (var h in f.Move.Hits) if (f.IsActive(h)) live = h;
            if (_act != null || _streak > 0f) { DrawStreak(f, live, pos, order, dt); return; }
            // The boss's own moves are big enough to read without a swing drawn on top.
            var round = live != null && f.Move.Id == MoveId.CaptainSweep;
            _swing.enabled = live != null && (round || f.IsHero || f.Move.Id == MoveId.GruntSwing);
            if (!_swing.enabled) return;
            var box = f.HitBox(live);
            if (round)
            {
                // Lies flat, because this one goes right across the floor in front of it. It is as deep as the hit.
                var open = Mathf.Clamp01((f.MoveTime - live.From + 1f) / 4f);
                _swing.transform.SetPositionAndRotation(new Vector3(pos.x + box.Half.X * 1.25f * f.Facing, _floor + 0.75f, box.Center.Z), ViewMap.Flat);
                Draw.Size(_swing, box.Half.X * 1.7f, box.Half.Z * 2.7f * Mathf.Lerp(0.6f, 1f, open));
                if (f.Facing < 0) _swing.transform.localScale = Vector3.Scale(_swing.transform.localScale, new Vector3(-1f, 1f, 1f));
                _swing.color = new Color(1f, 0.85f, 0.35f, 0.9f); _swing.sortingOrder = order - 20;
                return;
            }
            // The leading edge of the arc is the real reach of the attack.
            var high = box.Half.Y * 2.2f; var wide = high * 0.42f;
            var front = new Vector3((box.Half.X - wide * 0.45f) * f.Facing, 0f, 0f);
            _swing.transform.SetPositionAndRotation(ViewMap.World(box.Center) + front + (pos - ViewMap.World(f.Pos)), ViewMap.Upright);
            Draw.Size(_swing, wide, high);
            var s = _swing.transform.localScale;
            if (f.Facing < 0) s.x = -s.x;
            _swing.transform.localScale = s;
            _swing.color = f.IsHero ? new Color(1f, 0.90f, 0.42f, 1f) : new Color(1f, 0.55f, 0.45f, 0.9f);
            _swing.sortingOrder = order - 20; // Behind the attacker, so faces stay readable.
        }

        /// <summary>A hero's streak: claw marks, a rainbow, fire and ice. It opens up during the hit and fades just after.</summary>
        private void DrawStreak(Fighter f, HitDef live, Vector3 pos, int order, float dt)
        {
            if (live == null || _act == null)
            {
                _struck = false;
                _streak = Mathf.MoveTowards(_streak, 0f, dt * 11f);
                _swing.enabled = _streak > 0f; _swingBack.enabled &= _streak > 0f;
                var fade = _swing.color; fade.a = _streak; _swing.color = _swingBack.color = fade;
                return;
            }
            _streak = 1f;
            var box = f.HitBox(live);
            var stab = _act.Slash == Slash.Thrust && _rig.thrust != null;
            var sprite = stab ? _rig.thrust : _rig.swing != null ? _rig.swing : _art.swing;
            var open = Mathf.Lerp(0.7f, 1f, Mathf.Clamp01((f.MoveTime - live.From) / Mathf.Max(1f, Mathf.Min(4f, live.To - live.From))));
            var size = sprite.bounds.size;
            var high = box.Half.Y * 2.2f * open; var wide = Mathf.Min(0.95f, box.Half.Y * 2.2f * size.x / size.y);
            if (stab) { wide = 1.25f * open; high = 1.1f * open; }
            // Out in front of the hero, not on top of it. That may pass the end of the hit box, but only by a little.
            var reach = (box.Center.X - f.Pos.X) * f.Facing + box.Half.X;
            var clear = _rig.artHeight * _rig.texture.width / _rig.texture.height * 0.5f + _act.Hit.Push * 0.5f;
            var ahead = Mathf.Clamp(clear - (reach - wide), Mathf.Min(0.1f, _rig.swingAhead), _rig.swingAhead);
            var at = ViewMap.World(box.Center) + new Vector3((box.Half.X + ahead - wide * 0.5f) * f.Facing, 0f, 0f) + (pos - ViewMap.World(f.Pos));
            Streak(_swing, sprite, at, wide, high, f.Facing < 0, _act.Slash == Slash.Up, order + StreakLayer());
            _swingBack.enabled = _act.Slash == Slash.Cross;
            if (_swingBack.enabled) Streak(_swingBack, sprite, at - new Vector3(wide * 0.2f * f.Facing, 0f, 0f), wide * 0.8f, high * 0.8f, f.Facing < 0, true, order + (_rig.swingInFront ? -20 : StreakLayer() - 1));

            if (_struck) return;
            _struck = true;
            var tip = at + new Vector3(wide * 0.3f * f.Facing, 0f, 0f);
            foreach (var c in _rig.sparks) _effects.Sparkles(tip, 1, c);
            if (_act.Stomp && !f.Airborne) _effects.Dust(new Vector3(pos.x + 0.5f * f.Facing, _floor, pos.z), 1.2f * f.Facing, 4);
        }

        private void Streak(SpriteRenderer r, Sprite sprite, Vector3 at, float wide, float high, bool left, bool up, int order)
        {
            r.enabled = true; r.sprite = sprite;
            r.transform.SetPositionAndRotation(at, ViewMap.Upright);
            Draw.Size(r, wide, high);
            var s = r.transform.localScale;
            r.transform.localScale = new Vector3(left ? -s.x : s.x, up ? -s.y : s.y, 1f);
            r.color = _rig.swing != null ? Color.white : new Color(1f, 0.90f, 0.42f, 1f);
            r.sortingOrder = order;
        }

        private void DrawHeroExtras(Fighter f, PlayerSlot slot, Vector3 ground, Vector3 pos, int order, float dt)
        {
            var mine = _config.playerColors[slot.Index];
            var charged = slot.Meter >= _config.content.Tuning.MeterMax && slot.Vital == Vital.Standing;
            _ring.transform.SetPositionAndRotation(ground, ViewMap.Flat);
            var beat = charged ? 1.12f + Mathf.Sin(Time.time * 7f) * 0.07f : 1f;
            Draw.Size(_ring, 1.75f * beat, 1.35f * beat);
            _ring.color = charged ? Color.Lerp(mine, new Color(1f, 0.84f, 0.25f), 0.5f + 0.5f * Mathf.Sin(Time.time * 7f)) : mine;
            _ring.enabled = slot.Vital != Vital.Out && !HidePlayerMarks;
            if (charged && dt > 0f && Random.value < dt * 5f)
                _effects.Sparkles(pos + new Vector3(Random.Range(-0.8f, 0.8f), Random.Range(0.3f, 1.9f), 0), 1, new Color(1f, 0.9f, 0.45f));

            var up = f.State == FighterState.Block;
            _shieldAge = up ? _shieldAge + dt : 0f;
            _shield.enabled = up;
            if (!up) return;
            // Pops up with a little overshoot, then its outline is redrawn eight times a second like a flipbook.
            var t = Mathf.Clamp01(_shieldAge / 0.14f);
            var grow = 1f + 0.35f * Mathf.Sin(t * Mathf.PI) * (1f - t) - (1f - t) * 0.45f;
            _shield.sprite = _art.shield[(int)(Time.time * 8f) % _art.shield.Length];
            _shield.transform.SetPositionAndRotation(pos + new Vector3(0, 1.0f, 0), ViewMap.Upright);
            Draw.Size(_shield, 3.2f * grow * (1f + _shieldHit * 0.14f), 2.95f * grow * (1f - _shieldHit * 0.1f));
            var tone = Color.Lerp(Color.Lerp(mine, Color.white, 0.12f), Color.white, _shieldHit * 0.8f);
            tone.a = 0.95f * t;
            _shield.color = tone;
            _shield.sortingOrder = order + 9;
        }

        /// <summary>The red floor area is the real hit area, so what a child sees is exactly what is dangerous.</summary>
        private void DrawDanger(Fighter f)
        {
            // A leap marks where it comes down and stays until it does. What a thrown thing hits is marked by the thing itself.
            var leap = f.State == FighterState.Attack && f.Move != null && f.Move.LeapY > 0f && (f.Telegraphing || f.Airborne);
            var shown = leap || (f.Telegraphing && !f.Move.ThrowOnly && !f.Flying); // A dive has its own mark.
            for (var i = 0; i < _danger.Length; i++) _danger[i].enabled = _dangerFill[i].enabled = shown && i == 0;
            if (!shown) return;
            var h = f.Move.Hits[0];
            if (leap)
            {
                var flight = 2f * f.Move.LeapY / _config.content.Tuning.Gravity * 60f; var at = ViewMap.World(f.Aim); var size = new Vector2(h.Half.X * 2f, h.Half.Z * 2f);
                var soon = Mathf.Clamp01(f.MoveTime / (h.From + flight));
                Lay(_danger[0], at, size, 0.6f + 0.3f * Mathf.Abs(Mathf.Sin(f.MoveTime * 0.3f)));
                Lay(_dangerFill[0], at, Vector2.Max(size * soon, new Vector2(0.81f, 0.81f)), 0.75f * Mathf.Clamp01(soon * 3f));
                return;
            }
            var box = f.HitBox(h);
            var near = Mathf.Clamp01(f.MoveTime / h.From); var strength = 0.55f + 0.3f * Mathf.Abs(Mathf.Sin(f.MoveTime * 0.3f));
            if (Sim != null) _path.Plan(f, Sim);
            else
            {
                float back = box.Center.X - box.Half.X * f.Facing, travel = f.Move.LungeSpeed * Mathf.Max(0f, f.Move.LungeTo - f.Move.LungeFrom) / 60f;
                _path.Stretches.Clear();
                _path.Stretches.Add(new DangerPath.Stretch { X0 = back, X1 = back + (box.Half.X * 2f + travel) * f.Facing, Y0 = _floor, Y1 = _floor });
            }
            var total = 0f; foreach (var p in _path.Stretches) total += Mathf.Abs(p.X1 - p.X0);
            var filled = Mathf.Max(0.85f, total * near); // Runs along the whole way, from one piece into the next.
            for (var i = 0; i < _path.Stretches.Count && i < _danger.Length; i++)
            {
                var p = _path.Stretches[i]; var length = Mathf.Abs(p.X1 - p.X0); var share = Mathf.Clamp01(filled / length);
                filled -= length;
                _danger[i].enabled = true; _dangerFill[i].enabled = share > 0f;
                Lay(_danger[i], p, 1f, box, strength);
                if (share > 0f) Lay(_dangerFill[i], p, share, box, 0.75f);
            }
        }

        /// <summary>Lies on its stretch of floor, tilted along with it on a ramp.</summary>
        private static void Lay(SpriteRenderer r, in DangerPath.Stretch p, float share, Box box, float strength)
        {
            var from = new Vector3(p.X0, p.Y0, box.Center.Z); var to = Vector3.Lerp(from, new Vector3(p.X1, p.Y1, box.Center.Z), share);
            Lay(r, (from + to) * 0.5f, new Vector2(Vector3.Distance(from, to), box.Half.Z * 2f), strength);
            r.transform.rotation = Quaternion.Euler(0f, 0f, Mathf.Atan((p.Y1 - p.Y0) / (p.X1 - p.X0)) * Mathf.Rad2Deg) * ViewMap.Flat;
        }

        private static void Lay(SpriteRenderer r, Vector3 at, Vector2 size, float strength)
        {
            r.transform.SetPositionAndRotation(at, ViewMap.Flat);
            r.size = size;
            r.color = new Color(1f, 1f, 1f, strength);
        }

        /// <summary>Stars circle over the head of anyone who can not defend itself, faster and more of them when it is dizzy.</summary>
        private void DrawStars(Fighter f, int order)
        {
            var many = f.State != FighterState.Tired ? 0 : f.Dizzy ? 5 : 3;
            var grow = Mathf.Clamp01(f.StateTicks / 8f) * Mathf.Clamp01((f.TiredFor > 0 ? f.TiredFor - f.StateTicks : 60) / 10f);
            var top = many == 0 ? Vector3.zero : _pivot.TransformPoint(new Vector3(0f, _rig.lift + _rig.artHeight, 0f)) + ViewMap.Upright * Vector3.up * 0.16f;
            var wide = 0.32f + _rig.artHeight * 0.16f; var size = 0.24f + _rig.artHeight * 0.07f;
            for (var i = 0; i < _stars.Length; i++)
            {
                var s = _stars[i]; s.enabled = i < many;
                if (!s.enabled) continue;
                var a = _clock * (f.Dizzy ? 7.5f : 3.6f) + i * Mathf.PI * 2f / many; var near = -Mathf.Sin(a); // 1 at the front of the circle.
                s.transform.SetPositionAndRotation(top + ViewMap.Upright * new Vector3(Mathf.Cos(a) * wide, -near * wide * 0.3f, 0f), ViewMap.Upright * Quaternion.Euler(0f, 0f, Mathf.Sin(_clock * 5f + i) * 18f));
                Draw.Size(s, size * grow * (1f + near * 0.16f), size * grow * (1f + near * 0.16f));
                s.sortingOrder = order + (near > 0f ? 14 : -14);
            }
        }

        private void KickDust(Fighter f, Vector3 ground, float dt)
        {
            if (dt > 0f)
            {
                if (_wasAirborne && !f.Airborne) _effects.Dust(ground, 0f, f.Armored ? 6 : 3);
                var heavy = f.State == FighterState.Attack && (f.Move.Id == MoveId.BruteSmash || f.Move.Id == MoveId.BossSlam || f.Move.Id == MoveId.BossInkSlam || f.Move.Id == MoveId.CaptainSlam || f.Move.Id == MoveId.WhistleSlam);
                if (heavy && !_boomed && f.MoveTime >= f.Move.Hits[0].From)
                {
                    var ahead = ground + new Vector3(f.Facing * (f.Move.Hits[0].Offset.X + f.Move.Hits[0].Half.X * 0.4f), 0f, 0f);
                    if (!f.IsHero && f.Def.Kind == EnemyKind.BaronBrainfreeze) _effects.Frost(ahead);
                    _effects.Dust(ahead, 2.2f * f.Facing, f.Armored ? 6 : 4); _effects.Dust(ground, -1.6f * f.Facing, 3);
                }
                _boomed = heavy && f.MoveTime >= f.Move.Hits[0].From;
                if (f.State == FighterState.Dodge && _was != FighterState.Dodge && !f.Airborne) _effects.Dust(ground, -f.Vel.X * 0.15f, 4);
                var rushing = f.State == FighterState.Attack && !f.Airborne && Mathf.Abs(f.Vel.X) > 8f;
                _dust -= dt * (rushing ? 4f : 1f);
                if (_dust <= 0f && (rushing || (f.State == FighterState.Free && !f.Airborne && Mathf.Abs(f.Vel.X) > 2f)))
                {
                    _effects.Dust(ground, -Mathf.Sign(f.Vel.X) * 0.8f, 1);
                    _dust = 0.26f;
                }
            }
            _wasAirborne = f.Airborne; _was = f.State;
        }
    }
}

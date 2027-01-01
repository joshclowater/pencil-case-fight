using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;
using Terrain = PencilCase.Sim.Terrain; // Unity has one too.

namespace PencilCase.Game.Views
{
    /// <summary>Draws the world: camera, stage, fighters, hazards, pickups and effects. Created by GameRunner.</summary>
    public sealed class BeltView : MonoBehaviour
    {
        /// <summary>A fighter's drawing, and the flat parts of it that lie on whatever the fighter stands on.</summary>
        private sealed class Actor { public FighterView View; public readonly List<SpriteRenderer> Marks = new List<SpriteRenderer>(); public readonly List<int> Layers = new List<int>(); }

        private sealed class Heart { public SpriteRenderer Body, Shadow; public float Age; }

        /// <summary>What a beaten boss goes up in.</summary>
        private static readonly Color[] Confetti = { new Color(1f, 0.55f, 0.15f), new Color(1f, 0.85f, 0.35f), Color.white, new Color(0.97f, 0.75f, 0.80f), new Color(0.72f, 0.53f, 0.34f) };

        /// <summary>The king bursts into lettuce, cheese and sesame seeds.</summary>
        private static readonly Color[] Salad = { new Color(0.47f, 0.74f, 0.27f), new Color(0.98f, 0.95f, 0.84f), new Color(1f, 0.80f, 0.22f), new Color(0.64f, 0.84f, 0.38f), new Color(0.97f, 0.90f, 0.70f), new Color(0.86f, 0.25f, 0.18f) };

        private GameConfig _config;
        private ArtSet _art;
        private Effects _effects;
        private StageView _stage;
        private HazardView _hazards;
        private CameoView _cameo;
        /// <summary>The opening scene. It takes the camera while it runs.</summary>
        public IntroView Intro { get; private set; }
        /// <summary>How much of the world is in sight to each side right now.</summary>
        public float HalfWidth { get; private set; } = 8f;
        private Camera _camera;
        private float _shake;
        private readonly Dictionary<int, Actor> _views = new Dictionary<int, Actor>();
        private readonly Dictionary<int, Heart> _pickups = new Dictionary<int, Heart>();
        private readonly HashSet<int> _seen = new HashSet<int>();
        private readonly List<int> _gone = new List<int>();
        private readonly List<SpriteRenderer> _boxes = new List<SpriteRenderer>();
        private int _boxCount;

        public bool ShowBoxes;
        /// <summary>For taking pictures: looks here instead of where the game is.</summary>
        public float? LookAt;
        public Camera Camera => _camera;

        public void Init(GameConfig config, Camera cam)
        {
            _config = config; _camera = cam; _art = config.art;
            _effects = new Effects(transform, _art);
            Diorama.SetUp(cam);
            Diorama.Light(transform, _art.diorama);

            _stage = Child<StageView>("Stage View"); _stage.Init(config, _effects);
            _hazards = Child<HazardView>("Hazards"); _hazards.Init(_art, _effects);
            _cameo = Child<CameoView>("Cameo"); _cameo.Init(config, _effects);
            Intro = Child<IntroView>("Opening Scene View"); Intro.Init(config, _effects);
        }

        /// <summary>For art that is downloaded while the game is already running.</summary>
        public void Renew(int level) => _stage.Renew(level);
        public void Add(LevelPart part) => _stage.Add(part);
        public void AddWall(int level, int zone) => _stage.AddWall(level, zone);

        private T Child<T>(string label) where T : Component
        {
            var go = new GameObject(label);
            go.transform.SetParent(transform, false);
            return go.AddComponent<T>();
        }

        public void OnEvents(GameSim sim)
        {
            foreach (var e in sim.Events)
            {
                _views.TryGetValue(e.Id, out var actor);
                var view = actor?.View;
                var at = ViewMap.World(e.Pos) + Vector3.up;
                _stage.OnEvent(e); _hazards.OnEvent(e);
                switch (e.Type)
                {
                    case SimEventType.Hit:
                        if (view != null) view.OnHit();
                        if (Resisted(sim, e)) break; // It gets its own effect.
                        _effects.Hit(at, e.Value >= Effects.BigHit); Shake(e.Value >= Effects.BigHit ? 0.09f : 0.04f);
                        break;
                    case SimEventType.Blocked:
                        if (view != null) view.OnBlocked();
                        _effects.Block(at, e.Id >= 1 && e.Id <= GameSim.MaxPlayers ? _config.playerColors[e.Id - 1] : Color.white); Shake(0.05f);
                        break;
                    case SimEventType.Resisted: if (view != null) view.OnResisted(); _effects.Clank(at); Shake(0.04f); break;
                    case SimEventType.Bonked: _effects.Bonk(at + Vector3.up * 0.4f, Ground(sim, e.Pos)); Shake(0.3f); break;
                    case SimEventType.BossEnraged: _effects.Rage(at + Vector3.up * 0.5f); Shake(0.4f); break;
                    case SimEventType.Bounced: _effects.Sparkles(at - Vector3.up * 0.7f, 8, new Color(1f, 0.9f, 0.45f)); _effects.Dust(Ground(sim, e.Pos), 0f, 4); break;
                    case SimEventType.BlockHit: Shake(0.04f); break;
                    case SimEventType.BlockBroken: Shake(0.14f); break;
                    case SimEventType.HazardLanded: Shake((HazardKind)(int)e.Value == HazardKind.MegaMeatball ? 0.25f : 0.03f); break;
                    case SimEventType.HazardReturned: Shake(0.12f); break;
                    case SimEventType.Ko:
                        _effects.Ko(at); Shake(0.12f);
                        foreach (var f in sim.Fighters) if (f.Id == e.Id && f.Def != null && f.Def.Rank == EnemyRank.Boss) { var king = f.Def.Kind == EnemyKind.KingMegaMelt; _effects.Bits(at + Vector3.up, king ? Salad : Confetti, king ? 60 : 30, king ? 9f : 7f); }
                        break;
                    case SimEventType.Healed: _effects.Hearts(at); break;
                    case SimEventType.Revived: _effects.Hearts(at); _effects.Sparkles(at, 8, Color.white); break;
                    case SimEventType.DroppedIn:
                    case SimEventType.HeroChanged: _effects.Sparkles(at, 7, Color.white); break;
                    case SimEventType.UltimateFired: _effects.Ultimate(at, e.Id <= GameSim.MaxPlayers ? _config.playerColors[e.Id - 1] : Color.white); Shake(0.45f); break;
                    case SimEventType.Downed: Shake(0.15f); break;
                }
            }
        }

        /// <summary>Whether the enemy in this Hit shrugged it off. The rules say so in the same tick.</summary>
        private static bool Resisted(GameSim sim, in SimEvent hit)
        {
            foreach (var e in sim.Events) if (e.Type == SimEventType.Resisted && e.Id == hit.Id && e.SourceId == hit.SourceId) return true;
            return false;
        }

        private static Vector3 Ground(GameSim sim, Vec3 at) => new Vector3(at.X, Mathf.Min(at.Y, sim.Stage.Terrain.Floor(at.X, at.Z)), at.Z);

        public void Render(GameSim sim, float alpha, bool running)
        {
            var t = sim.Tuning; var ground = sim.Stage.Terrain;
            var live = running ? Time.deltaTime : 0f;
            // The last sparks of a run burn out behind the scores instead of freezing in the air.
            var show = sim.Paused == PauseReason.None ? Time.deltaTime : 0f;
            _shake = Mathf.MoveTowards(_shake, 0f, Time.deltaTime * 0.9f);
            var x = LookAt ?? Mathf.Lerp(sim.Stage.PrevCameraX, sim.Stage.CameraX, alpha);
            var shot = Intro.Render(sim, alpha, live);
            HalfWidth = shot?.HalfWidth ?? t.HalfWidth;
            Diorama.Frame(_camera, HalfWidth, _camera.aspect);
            var focus = shot?.Focus ?? new Vector3(x, StageView.FocusHeight + StageView.CameraHeight(sim, x), t.Depth * 0.5f);
            if (shot != null) x = focus.x;
            var shake = Mathf.Max(_shake, Intro.Shake);
            var jitter = shake > 0 ? new Vector3(Mathf.Sin(Time.time * 71f), Mathf.Cos(Time.time * 83f), 0) * shake : Vector3.zero;
            _camera.transform.position = focus - _camera.transform.forward * Diorama.Distance + jitter;

            _stage.Render(sim, x, show);

            _seen.Clear();
            foreach (var f in sim.Fighters)
            {
                _seen.Add(f.Id);
                var slot = f.IsHero ? sim.Slots[f.Slot] : null;
                if (!_views.TryGetValue(f.Id, out var v)) _views[f.Id] = v = Create(f, slot);
                v.View.Sim = sim;
                v.View.Render(f, slot, alpha, live);
                for (var i = 0; i < v.Marks.Count; i++) v.Marks[i].sortingOrder = ViewMap.OnFloor(ground, v.Marks[i].transform.position, v.Layers[i]);
            }
            _gone.Clear();
            foreach (var id in _views.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone) { Destroy(_views[id].View.gameObject); _views.Remove(id); }

            _hazards.Render(sim, x, alpha, live);
            _cameo.Render(sim, x, live);
            RenderPickups(sim, live);
            _effects.Step(show);
            RenderBoxes(sim);
        }

        private Actor Create(Fighter f, PlayerSlot slot)
        {
            var prefab = slot != null ? _config.heroes[slot.HeroIndex].viewPrefab : _config.Look(f.Def.Kind).viewPrefab;
            FighterView v;
            if (prefab != null) v = Instantiate(prefab, transform);
            else
            {
                var go = new GameObject(slot != null ? "Hero P" + (slot.Index + 1) : f.Def.Kind + " " + f.Id);
                go.transform.SetParent(transform, false);
                v = go.AddComponent<PuppetFighterView>();
            }
            v.Setup(_config, f, slot, _effects);
            var actor = new Actor { View = v };
            foreach (var r in v.GetComponentsInChildren<SpriteRenderer>(true))
                if (r.sortingOrder >= ViewMap.MarkerOrder && r.sortingOrder < ViewMap.ShadowOrder + 10) { actor.Marks.Add(r); actor.Layers.Add(r.sortingOrder); }
            return actor;
        }

        /// <summary>Drops a hero's view when a custom view prefab has to be swapped in. Puppets change by themselves.</summary>
        public void Rebuild(int fighterId, CharacterProfile hero)
        {
            if (hero.viewPrefab == null && _views.TryGetValue(fighterId, out var old) && old.View is PuppetFighterView) return;
            if (!_views.TryGetValue(fighterId, out var v)) return;
            Destroy(v.View.gameObject); _views.Remove(fighterId);
        }

        /// <summary>Forget every drawing. Used when a different game starts, because ids begin again.</summary>
        public void Clear()
        {
            foreach (var v in _views.Values) Destroy(v.View.gameObject);
            foreach (var h in _pickups.Values) Drop(h);
            _views.Clear(); _pickups.Clear();
            _hazards.Clear(); _cameo.End();
        }

        private void RenderPickups(GameSim sim, float dt)
        {
            _seen.Clear();
            foreach (var p in sim.Stage.Pickups)
            {
                _seen.Add(p.Id);
                if (!_pickups.TryGetValue(p.Id, out var h))
                {
                    h = _pickups[p.Id] = new Heart { Body = Draw.Sprite(transform, "Heart", _art.heart, _art.cutout, 0, Color.white) };
                    h.Shadow = Draw.Sprite(transform, "Heart Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, new Color(0.25f, 0.16f, 0.1f, 0.35f));
                }
                h.Age += dt;
                var r = h.Body; var spot = ViewMap.World(p.Pos);
                // Jumps in, bounces twice, lower each time, and then floats.
                var hop = h.Age < 0.42f ? Arc(h.Age / 0.42f) * 1.5f : h.Age < 0.72f ? Arc((h.Age - 0.42f) / 0.3f) * 0.5f : 0f;
                var grow = Mathf.Lerp(0.3f, 1f, h.Age / 0.2f);
                var beat = (1f + Mathf.Pow(Mathf.Abs(Mathf.Sin(Time.time * 3.2f)), 6f) * 0.14f) * grow; // A double-thump, like a heartbeat.
                r.transform.SetPositionAndRotation(spot + Vector3.up * (0.85f + hop + Mathf.Sin(Time.time * 2.4f) * 0.12f), ViewMap.Upright);
                Draw.Size(r, 1.05f * beat, 0.94f * beat);
                var shade = grow * (1f - 0.25f * hop);
                StandIn.Flat(h.Shadow, spot, 0.87f * shade, 0.57f * shade);
                h.Shadow.sortingOrder = ViewMap.OnFloor(sim.Stage.Terrain, spot, ViewMap.ShadowOrder);
                if (dt > 0f && Random.value < dt * 3f) _effects.Sparkles(r.transform.position + new Vector3(Random.Range(-0.6f, 0.6f), Random.Range(-0.4f, 0.5f), 0), 1, Color.white);
                r.sortingOrder = ViewMap.Order(StageView.InSight(sim.Stage.Terrain, spot, 0.85f));
            }
            _gone.Clear();
            foreach (var id in _pickups.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone) { Drop(_pickups[id]); _pickups.Remove(id); }
        }

        private static void Drop(Heart h) { Destroy(h.Body.gameObject); Destroy(h.Shadow.gameObject); }

        private static float Arc(float t) => 4f * t * (1f - t);

        private void Shake(float amount) => _shake = Mathf.Max(_shake, amount);

        // ---- F1: the boxes the rules actually use ----

        private void RenderBoxes(GameSim sim)
        {
            _boxCount = 0;
            if (ShowBoxes)
            {
                foreach (var f in sim.Fighters)
                {
                    DrawBox(f.Hurtbox, f.Ground, f.CanBeHit ? new Color(0.2f, 0.9f, 0.3f, 0.35f) : new Color(0.3f, 0.6f, 1f, 0.35f));
                    if (f.State != FighterState.Attack) continue;
                    foreach (var h in f.Move.Hits) if (f.IsActive(h)) DrawBox(f.HitBox(h), f.Ground, new Color(1f, 0.1f, 0.1f, 0.45f));
                }
                OutlineStage(sim); OutlineHazards(sim);
            }
            for (var i = _boxCount; i < _boxes.Count; i++) _boxes[i].enabled = false;
        }

        private void DrawBox(Box b, float floor, Color c)
        {
            var side = NextBox(c); // Width and height, standing up.
            side.transform.SetPositionAndRotation(ViewMap.World(b.Center), Quaternion.identity);
            Draw.Size(side, b.Half.X * 2, b.Half.Y * 2);
            c.a *= 0.8f;
            var foot = NextBox(c); // Width and depth, on the floor.
            foot.transform.SetPositionAndRotation(new Vector3(b.Center.X, floor, b.Center.Z), ViewMap.Flat);
            Draw.Size(foot, b.Half.X * 2, b.Half.Z * 2);
        }

        private void OutlineStage(GameSim sim)
        {
            var stage = sim.Stage; var ground = stage.Terrain; var x = LookAt ?? stage.CameraX; var wide = sim.Tuning.HalfWidth + 1f;
            // Where the walkable floor begins and ends.
            for (var i = -(int)wide; i < wide; i++)
            {
                float a = x + i, b = a + 1f; var belt = new Color(1f, 1f, 1f, 0.8f);
                DrawLine(new Vector3(a, ground.Base(a), ground.ZMin(a)), new Vector3(b, ground.Base(b), ground.ZMin(b)), belt);
                DrawLine(new Vector3(a, ground.Base(a), ground.ZMax(a)), new Vector3(b, ground.Base(b), ground.ZMax(b)), belt);
            }
            foreach (var b in ground.Blocks)
            {
                var d = b.Def;
                if (b.Broken || d.X1 < x - wide || d.X0 > x + wide) continue;
                var c = d.Hits > 0 ? new Color(1f, 0.55f, 0.1f) : new Color(0.1f, 0.2f, 0.9f); var low = ground.Base((d.X0 + d.X1) * 0.5f);
                DrawRect(d.X0, d.X1, d.Z0, d.Z1, low, low, c); DrawRect(d.X0, d.X1, d.Z0, d.Z1, d.Top0, d.Top1, c);
                DrawLine(new Vector3(d.X0, low, d.Z0), new Vector3(d.X0, d.Top0, d.Z0), c); DrawLine(new Vector3(d.X1, low, d.Z0), new Vector3(d.X1, d.Top1, d.Z0), c);
                DrawLine(new Vector3(d.X0, low, d.Z1), new Vector3(d.X0, d.Top0, d.Z1), c); DrawLine(new Vector3(d.X1, low, d.Z1), new Vector3(d.X1, d.Top1, d.Z1), c);
            }
            foreach (var s in stage.Surfaces)
            {
                if (Mathf.Abs(s.X - x) > wide + s.HalfX) continue;
                var y = ground.Base(s.X);
                DrawOval(new Vector3(s.X, y, s.Z), s.HalfX, s.HalfZ, Color.magenta);
            }
            foreach (var f in stage.Fans)
            {
                if (Mathf.Abs(f.X - x) > wide + f.Reach) continue;
                var c = stage.Blowing(f) ? Color.cyan : Color.gray;
                if (f.Kind == FanKind.Steam) { DrawOval(new Vector3(f.X, ground.Base(f.X), f.Z), f.Mouth, f.Mouth, c); continue; }
                if (f.Kind == FanKind.Conveyor) { float end = f.X + f.Reach, low = ground.Base(f.X + 0.1f); DrawRect(f.X, end, ground.ZMin(end), ground.ZMax(end), low, low, c); continue; }
                Vector3 At(float along, float side) => new Vector3(f.X + f.WayX * along + f.WayZ * side, ground.Base(f.X), f.Z + f.WayZ * along - f.WayX * side);
                Vector3 a = At(0f, -f.Mouth), b = At(0f, f.Mouth), d = At(f.Reach, f.Spread), e = At(f.Reach, -f.Spread);
                DrawLine(a, b, c); DrawLine(b, d, c); DrawLine(d, e, c); DrawLine(e, a, c);
            }
            foreach (var p in stage.Pads)
                if (Mathf.Abs(p.X - x) < wide) DrawRect(p.X - p.Half, p.X + p.Half, p.Z - p.Half, p.Z + p.Half, ground.Base(p.X), ground.Base(p.X), stage.PadIsUp(p) ? Color.green : Color.gray);
        }

        private void OutlineHazards(GameSim sim)
        {
            foreach (var h in sim.Hazards)
            {
                var half = h.Def.Half; var c = new Color(1f, 0.1f, 0.1f, 0.45f);
                if (h.Def.Motion == HazardMotion.Lob) DrawRect(h.Target.X - half.X, h.Target.X + half.X, h.Target.Z - half.Z, h.Target.Z + half.Z, h.Target.Y, h.Target.Y, Color.red);
                else if (h.Def.Motion == HazardMotion.Straight) DrawBox(new Box(h.Pos, half), h.Pos.Y - h.Def.Height, c);
                else
                {
                    DrawOval(ViewMap.World(h.Pos), h.Radius + half.X, h.Radius + half.X, Color.red);
                    if (h.PrevRadius > half.X) DrawOval(ViewMap.World(h.Pos), h.PrevRadius - half.X, h.PrevRadius - half.X, Color.red);
                }
            }
        }

        private void DrawRect(float x0, float x1, float z0, float z1, float y0, float y1, Color c)
        {
            Vector3 a = new Vector3(x0, y0, z0), b = new Vector3(x1, y1, z0), d = new Vector3(x1, y1, z1), e = new Vector3(x0, y0, z1);
            DrawLine(a, b, c); DrawLine(b, d, c); DrawLine(d, e, c); DrawLine(e, a, c);
        }

        private void DrawOval(Vector3 middle, float halfX, float halfZ, Color c)
        {
            const int sides = 24;
            var from = middle + new Vector3(halfX, 0, 0);
            for (var i = 1; i <= sides; i++)
            {
                var a = i * Mathf.PI * 2f / sides; var to = middle + new Vector3(Mathf.Cos(a) * halfX, 0, Mathf.Sin(a) * halfZ);
                DrawLine(from, to, c);
                from = to;
            }
        }

        /// <summary>Lies in the plane of the screen, so it is equally thick whichever way it runs.</summary>
        private void DrawLine(Vector3 a, Vector3 b, Color c)
        {
            // Both ends are moved along the line of sight until they are equally far away. Then it covers the real edge.
            Vector3 eye = _camera.transform.position, way = _camera.transform.forward; var far = Vector3.Dot((a + b) * 0.5f - eye, way);
            a = eye + (a - eye) * (far / Vector3.Dot(a - eye, way)); b = eye + (b - eye) * (far / Vector3.Dot(b - eye, way));
            float across = b.x - a.x, up = ViewMap.Screen(b.y - a.y, b.z - a.z);
            var r = NextBox(c);
            r.transform.SetPositionAndRotation((a + b) * 0.5f, ViewMap.Upright * Quaternion.Euler(0, 0, Mathf.Atan2(up, across) * Mathf.Rad2Deg));
            Draw.Size(r, Mathf.Sqrt(across * across + up * up) + 0.03f, 0.04f);
        }

        private SpriteRenderer NextBox(Color c)
        {
            if (_boxCount == _boxes.Count) _boxes.Add(Draw.Sprite(transform, "Box", _art.square, _art.cutout, ViewMap.EffectOrder + 10, c));
            var r = _boxes[_boxCount++];
            r.enabled = true; r.color = c;
            return r;
        }
    }
}

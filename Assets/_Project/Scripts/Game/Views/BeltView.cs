using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>Draws the world: camera, page and desk, fighters, pickups and effects. Created by GameRunner.</summary>
    public sealed class BeltView : MonoBehaviour
    {
        private GameConfig _config;
        private ArtSet _art;
        private Effects _effects;
        private Camera _camera;
        private float _shake;
        private readonly Dictionary<int, FighterView> _views = new Dictionary<int, FighterView>();
        private readonly Dictionary<int, SpriteRenderer> _pickups = new Dictionary<int, SpriteRenderer>();
        private readonly HashSet<int> _seen = new HashSet<int>();
        private readonly List<int> _gone = new List<int>();
        private readonly List<SpriteRenderer> _boxes = new List<SpriteRenderer>();
        private int _boxCount;

        public bool ShowBoxes;
        public Camera Camera => _camera;

        public void Init(GameConfig config, Camera cam)
        {
            _config = config; _camera = cam; _art = config.art;
            _effects = new Effects(transform, _art);
            cam.orthographic = true;
            cam.transform.rotation = ViewMap.Upright;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.98f, 0.96f, 0.91f);
            cam.nearClipPlane = 0.1f; cam.farClipPlane = 80f;

            const float from = -18f, to = 84f;
            var back = config.content.Tuning.Depth + 0.6f;
            var pageSize = new Vector2(18f, 18f * 1.08f * _art.page.bounds.size.y / _art.page.bounds.size.x);
            for (var x = from + pageSize.x * 0.5f; x < to; x += pageSize.x)
            {
                var page = Draw.Sprite(transform, "Page", _art.page, _art.cutout, ViewMap.GroundOrder, Color.white);
                page.transform.SetPositionAndRotation(new Vector3(x, 0, back) + ViewMap.Upright * Vector3.up * pageSize.y * 0.5f, ViewMap.Upright);
                Draw.Size(page, pageSize.x + 0.02f, pageSize.y);
            }
            const float plank = 6f, front = -8f;
            for (var x = from + plank * 0.5f; x < to; x += plank)
            {
                var floor = Draw.Sprite(transform, "Floor", _art.floor, _art.cutout, ViewMap.GroundOrder + 1, Color.white);
                floor.transform.SetPositionAndRotation(new Vector3(x, 0, (back + front) * 0.5f), ViewMap.Flat);
                Draw.Size(floor, plank + 0.02f, back - front);
            }
            var edge = Draw.Sprite(transform, "Edge", _art.square, _art.cutout, ViewMap.GroundOrder + 2, new Color(0.23f, 0.18f, 0.16f));
            edge.transform.SetPositionAndRotation(new Vector3((from + to) * 0.5f, 0f, back), ViewMap.Flat);
            Draw.Size(edge, to - from, 0.09f);
        }

        public void OnEvents(GameSim sim)
        {
            foreach (var e in sim.Events)
            {
                _views.TryGetValue(e.Id, out var view);
                var at = ViewMap.World(e.Pos) + Vector3.up;
                switch (e.Type)
                {
                    case SimEventType.Hit:
                        if (view != null) view.OnHit();
                        _effects.Hit(at, e.Value >= Effects.BigHit); Shake(e.Value >= Effects.BigHit ? 0.09f : 0.04f);
                        break;
                    case SimEventType.Blocked:
                        if (view != null) view.OnBlocked();
                        _effects.Block(at, e.Id >= 1 && e.Id <= GameSim.MaxPlayers ? _config.playerColors[e.Id - 1] : Color.white); Shake(0.05f);
                        break;
                    case SimEventType.Ko: _effects.Ko(at); Shake(0.12f); break;
                    case SimEventType.Healed: _effects.Hearts(at); break;
                    case SimEventType.Revived: _effects.Hearts(at); _effects.Sparkles(at, 8, Color.white); break;
                    case SimEventType.DroppedIn:
                    case SimEventType.HeroChanged: _effects.Sparkles(at, 7, Color.white); break;
                    case SimEventType.UltimateFired: _effects.Ultimate(at, e.Id <= GameSim.MaxPlayers ? _config.playerColors[e.Id - 1] : Color.white); Shake(0.45f); break;
                    case SimEventType.Downed: Shake(0.15f); break;
                }
            }
        }

        public void Render(GameSim sim, float alpha, bool running)
        {
            var t = sim.Tuning;
            _shake = Mathf.MoveTowards(_shake, 0f, Time.deltaTime * 0.9f);
            var x = Mathf.Lerp(sim.Stage.PrevCameraX, sim.Stage.CameraX, alpha);
            _camera.orthographicSize = t.HalfWidth / _camera.aspect;
            var focus = new Vector3(x, 2.2f, t.Depth * 0.5f);
            var jitter = _shake > 0 ? new Vector3(Mathf.Sin(Time.time * 71f), Mathf.Cos(Time.time * 83f), 0) * _shake : Vector3.zero;
            _camera.transform.position = focus - _camera.transform.forward * 30f + jitter;

            _seen.Clear();
            foreach (var f in sim.Fighters)
            {
                _seen.Add(f.Id);
                var slot = f.IsHero ? sim.Slots[f.Slot] : null;
                if (!_views.TryGetValue(f.Id, out var v)) _views[f.Id] = v = Create(f, slot);
                v.Render(f, slot, alpha, running ? Time.deltaTime : 0f);
            }
            _gone.Clear();
            foreach (var id in _views.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone) { Destroy(_views[id].gameObject); _views.Remove(id); }

            RenderPickups(sim, running);
            _effects.Step(running ? Time.deltaTime : 0f);
            RenderBoxes(sim);
        }

        private FighterView Create(Fighter f, PlayerSlot slot)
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
            return v;
        }

        /// <summary>Drops a hero's view when a custom view prefab has to be swapped in. Puppets change by themselves.</summary>
        public void Rebuild(int fighterId, CharacterProfile hero)
        {
            if (hero.viewPrefab == null && _views.TryGetValue(fighterId, out var old) && old is PuppetFighterView) return;
            if (!_views.TryGetValue(fighterId, out var v)) return;
            Destroy(v.gameObject); _views.Remove(fighterId);
        }

        /// <summary>Forget every drawing. Used when a different game starts, because ids begin again.</summary>
        public void Clear()
        {
            foreach (var v in _views.Values) Destroy(v.gameObject);
            foreach (var p in _pickups.Values) Destroy(p.gameObject);
            _views.Clear(); _pickups.Clear();
        }

        private void RenderPickups(GameSim sim, bool running)
        {
            _seen.Clear();
            foreach (var p in sim.Stage.Pickups)
            {
                _seen.Add(p.Id);
                if (!_pickups.TryGetValue(p.Id, out var r))
                    _pickups[p.Id] = r = Draw.Sprite(transform, "Heart", _art.heart, _art.cutout, 0, Color.white);
                var shade = r.transform.childCount > 0 ? r.transform.GetChild(0) : null;
                if (shade == null)
                {
                    var made = Draw.Sprite(r.transform, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, new Color(0.25f, 0.16f, 0.1f, 0.35f));
                    shade = made.transform;
                }
                var beat = 1f + Mathf.Pow(Mathf.Abs(Mathf.Sin(Time.time * 3.2f)), 6f) * 0.14f; // A double-thump, like a heartbeat.
                r.transform.SetPositionAndRotation(ViewMap.World(p.Pos) + Vector3.up * (0.85f + Mathf.Sin(Time.time * 2.4f) * 0.12f), ViewMap.Upright);
                Draw.Size(r, 1.05f * beat, 0.94f * beat);
                shade.SetPositionAndRotation(ViewMap.World(p.Pos), ViewMap.Flat);
                var k = 1f / Mathf.Max(0.01f, r.transform.localScale.x); shade.localScale = new Vector3(0.34f * k, 0.22f * k, 1f);
                if (running && Random.value < Time.deltaTime * 3f) _effects.Sparkles(r.transform.position + new Vector3(Random.Range(-0.6f, 0.6f), Random.Range(-0.4f, 0.5f), 0), 1, Color.white);
                r.sortingOrder = ViewMap.Order(p.Pos.Z);
            }
            _gone.Clear();
            foreach (var id in _pickups.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone) { Destroy(_pickups[id].gameObject); _pickups.Remove(id); }
        }

        private void Shake(float amount) => _shake = Mathf.Max(_shake, amount);

        // ---- F1: the boxes the rules actually use ----

        private void RenderBoxes(GameSim sim)
        {
            _boxCount = 0;
            if (ShowBoxes)
                foreach (var f in sim.Fighters)
                {
                    DrawBox(f.Hurtbox, f.CanBeHit ? new Color(0.2f, 0.9f, 0.3f, 0.35f) : new Color(0.3f, 0.6f, 1f, 0.35f));
                    if (f.State != FighterState.Attack) continue;
                    foreach (var h in f.Move.Hits) if (f.IsActive(h)) DrawBox(f.HitBox(h), new Color(1f, 0.1f, 0.1f, 0.45f));
                }
            for (var i = _boxCount; i < _boxes.Count; i++) _boxes[i].enabled = false;
        }

        private void DrawBox(Box b, Color c)
        {
            var side = NextBox(c); // Width and height, standing up.
            side.transform.SetPositionAndRotation(ViewMap.World(b.Center), Quaternion.identity);
            Draw.Size(side, b.Half.X * 2, b.Half.Y * 2);
            c.a *= 0.8f;
            var foot = NextBox(c); // Width and depth, on the floor.
            foot.transform.SetPositionAndRotation(new Vector3(b.Center.X, 0, b.Center.Z), ViewMap.Flat);
            Draw.Size(foot, b.Half.X * 2, b.Half.Z * 2);
        }

        private SpriteRenderer NextBox(Color c)
        {
            if (_boxCount == _boxes.Count) _boxes.Add(Draw.Sprite(transform, "Box", _art.square, _art.cutout, ViewMap.EffectOrder + 1, c));
            var r = _boxes[_boxCount++];
            r.enabled = true; r.color = c;
            return r;
        }
    }
}

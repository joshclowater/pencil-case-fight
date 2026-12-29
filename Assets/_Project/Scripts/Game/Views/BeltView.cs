using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>Draws the world: camera, paper floor, fighters, pickups and effects. Created by GameRunner.</summary>
    public sealed class BeltView : MonoBehaviour
    {
        private sealed class Puff { public SpriteRenderer Renderer; public float Age, Life, Size; public Vector3 Velocity; }

        private GameConfig _config;
        private Camera _camera;
        private float _shake;
        private readonly Dictionary<int, FighterView> _views = new Dictionary<int, FighterView>();
        private readonly Dictionary<int, SpriteRenderer> _pickups = new Dictionary<int, SpriteRenderer>();
        private readonly HashSet<int> _seen = new HashSet<int>();
        private readonly List<int> _gone = new List<int>();
        private readonly List<Puff> _puffs = new List<Puff>();
        private readonly List<SpriteRenderer> _boxes = new List<SpriteRenderer>();
        private int _boxCount;

        public bool ShowBoxes;
        public Camera Camera => _camera;

        public void Init(GameConfig config, Camera cam)
        {
            _config = config; _camera = cam;
            cam.orthographic = true;
            cam.transform.rotation = ViewMap.Upright;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.86f, 0.92f, 0.96f);
            cam.nearClipPlane = 0.1f; cam.farClipPlane = 80f;

            var m = config.cutout; var depth = config.content.Tuning.Depth;
            const float from = -14f, to = 80f;
            var wall = Draw.Sprite(transform, "Page", config.paper, m, ViewMap.GroundOrder, Color.white);
            wall.drawMode = SpriteDrawMode.Tiled;
            wall.size = new Vector2((to - from), 12f);
            wall.transform.SetPositionAndRotation(new Vector3((from + to) * 0.5f, 6f, depth + 0.6f), Quaternion.identity);
            var floor = Draw.Sprite(transform, "Desk", config.square, m, ViewMap.GroundOrder + 1, new Color(0.93f, 0.85f, 0.70f));
            floor.transform.SetPositionAndRotation(new Vector3((from + to) * 0.5f, 0f, depth * 0.5f - 3f), ViewMap.Flat);
            Draw.Size(floor, to - from, depth + 7.2f);
            var edge = Draw.Sprite(transform, "Edge", config.square, m, ViewMap.GroundOrder + 2, new Color(0.23f, 0.22f, 0.26f));
            edge.transform.SetPositionAndRotation(new Vector3((from + to) * 0.5f, 0f, depth + 0.6f), ViewMap.Flat);
            Draw.Size(edge, to - from, 0.14f);
            for (var x = from; x < to; x += 4f)
            {
                var line = Draw.Sprite(transform, "Mark", config.square, m, ViewMap.GroundOrder + 2, new Color(0.80f, 0.70f, 0.54f));
                line.transform.SetPositionAndRotation(new Vector3(x, 0f, depth * 0.5f - 3f), ViewMap.Flat);
                Draw.Size(line, 0.06f, depth + 7.2f);
            }
        }

        public void OnEvents(GameSim sim)
        {
            foreach (var e in sim.Events)
            {
                _views.TryGetValue(e.Id, out var view);
                var at = ViewMap.World(e.Pos) + Vector3.up;
                switch (e.Type)
                {
                    case SimEventType.Hit: if (view != null) view.OnHit(); Burst(at, new Color(1f, 0.85f, 0.3f), 4, 0.35f); Shake(0.05f); break;
                    case SimEventType.Blocked: if (view != null) view.OnBlocked(); Burst(at, new Color(0.5f, 0.8f, 1f), 3, 0.3f); break;
                    case SimEventType.Ko: Burst(at, new Color(0.35f, 0.33f, 0.4f), 9, 0.5f); Shake(0.12f); break;
                    case SimEventType.Revived:
                    case SimEventType.Healed: Burst(at, new Color(1f, 0.5f, 0.6f), 6, 0.35f); break;
                    case SimEventType.DroppedIn: Burst(at, Color.white, 6, 0.4f); break;
                    case SimEventType.HeroChanged: Burst(at, Color.white, 6, 0.3f); break;
                    case SimEventType.UltimateFired: Burst(at, new Color(1f, 0.8f, 0.2f), 40, 1.1f, 14f); Shake(0.45f); break;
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
            var focus = new Vector3(x, 2.6f, t.Depth * 0.5f);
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

            RenderPickups(sim);
            RenderPuffs();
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
                v = go.AddComponent<CutoutFighterView>();
            }
            v.Setup(_config, f, slot);
            return v;
        }

        /// <summary>Drops a hero's view, so a custom view prefab is swapped in when the player changes hero.</summary>
        public void Rebuild(int fighterId)
        {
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

        private void RenderPickups(GameSim sim)
        {
            _seen.Clear();
            foreach (var p in sim.Stage.Pickups)
            {
                _seen.Add(p.Id);
                if (!_pickups.TryGetValue(p.Id, out var r))
                    _pickups[p.Id] = r = Draw.Sprite(transform, "Heart", _config.heart, _config.cutout, 0, Color.white);
                r.transform.SetPositionAndRotation(ViewMap.World(p.Pos) + Vector3.up * (0.6f + Mathf.Sin(Time.time * 4f) * 0.12f), ViewMap.Upright);
                Draw.Size(r, 0.9f, 0.9f);
                r.sortingOrder = ViewMap.Order(p.Pos.Z);
            }
            _gone.Clear();
            foreach (var id in _pickups.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone) { Destroy(_pickups[id].gameObject); _pickups.Remove(id); }
        }

        private void Shake(float amount) => _shake = Mathf.Max(_shake, amount);

        private void Burst(Vector3 at, Color color, int count, float size, float speed = 5f)
        {
            for (var i = 0; i < count; i++)
            {
                Puff p = null;
                foreach (var q in _puffs) if (!q.Renderer.enabled) { p = q; break; }
                if (p == null)
                {
                    p = new Puff { Renderer = Draw.Sprite(transform, "Puff", _config.disc, _config.cutout, ViewMap.EffectOrder, color) };
                    _puffs.Add(p);
                }
                var a = Random.value * Mathf.PI * 2f;
                p.Renderer.enabled = true; p.Renderer.color = color;
                p.Renderer.transform.SetPositionAndRotation(at, ViewMap.Upright);
                p.Age = 0; p.Life = 0.18f + Random.value * 0.2f; p.Size = size * (0.5f + Random.value * 0.6f);
                p.Velocity = ViewMap.Upright * new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0) * speed * (0.5f + Random.value);
            }
        }

        private void RenderPuffs()
        {
            foreach (var p in _puffs)
            {
                if (!p.Renderer.enabled) continue;
                p.Age += Time.deltaTime;
                if (p.Age >= p.Life) { p.Renderer.enabled = false; continue; }
                p.Renderer.transform.position += p.Velocity * Time.deltaTime;
                var s = p.Size * (1f - p.Age / p.Life);
                Draw.Size(p.Renderer, s, s);
            }
        }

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
            if (_boxCount == _boxes.Count) _boxes.Add(Draw.Sprite(transform, "Box", _config.square, _config.cutout, ViewMap.EffectOrder + 1, c));
            var r = _boxes[_boxCount++];
            r.enabled = true; r.color = c;
            return r;
        }
    }
}

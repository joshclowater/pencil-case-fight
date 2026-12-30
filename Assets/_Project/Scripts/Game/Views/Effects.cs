using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>Short-lived drawings: hit stars, dust, sparkles and rings. Reuses its sprites.</summary>
    public sealed class Effects
    {
        /// <summary>Damage from here on looks and sounds like a big hit.</summary>
        public const float BigHit = 11f;

        private sealed class Bit
        {
            public SpriteRenderer Renderer;
            public float Age, Life, From, To, Spin, Fall;
            public Vector3 Velocity;
            public Color Color;
            public bool Flat;
        }

        private readonly Transform _parent;
        private readonly ArtSet _art;
        private readonly List<Bit> _bits = new List<Bit>();

        public Effects(Transform parent, ArtSet art) { _parent = parent; _art = art; }

        private Bit Add(Sprite sprite, Vector3 at, float from, float to, float life, Color color, int order = ViewMap.EffectOrder)
        {
            Bit b = null;
            foreach (var x in _bits) if (!x.Renderer.enabled) { b = x; break; }
            if (b == null) _bits.Add(b = new Bit { Renderer = Draw.Sprite(_parent, "Effect", sprite, _art.cutout, order, color) });
            b.Renderer.enabled = true; b.Renderer.sprite = sprite; b.Renderer.sortingOrder = order; b.Renderer.color = b.Color = color;
            b.Renderer.transform.SetPositionAndRotation(at, ViewMap.Upright * Quaternion.Euler(0, 0, Random.Range(-25f, 25f)));
            b.Flat = false; b.Age = 0; b.Life = life; b.From = from; b.To = to; b.Spin = 0; b.Fall = 0; b.Velocity = Vector3.zero;
            Apply(b);
            return b;
        }

        private void Spray(Sprite sprite, Vector3 at, int count, float size, float speed, Color color, float fall = 0f)
        {
            for (var i = 0; i < count; i++)
            {
                var a = (i + Random.value) / count * Mathf.PI * 2f;
                var b = Add(sprite, at, size * Random.Range(0.6f, 1.1f), 0f, Random.Range(0.25f, 0.45f), color);
                b.Velocity = ViewMap.Upright * new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0) * speed * Random.Range(0.6f, 1.2f);
                b.Spin = Random.Range(-400f, 400f); b.Fall = fall;
            }
        }

        public void Hit(Vector3 at, bool big)
        {
            Add(_art.hitStar, at, big ? 0.9f : 0.5f, big ? 1.7f : 1.05f, big ? 0.2f : 0.13f, Color.white);
            Spray(_art.sparkle, at, big ? 5 : 2, 0.32f, 5f, Color.white, 6f);
        }

        public void Block(Vector3 at, Color color)
        {
            Add(_art.playerRing, at, 1.6f, 3.4f, 0.25f, color);
            Spray(_art.sparkle, at, 4, 0.36f, 4.5f, Color.white);
        }

        public void Ko(Vector3 at) { Hit(at, true); Spray(_art.puff, at, 6, 0.75f, 3.5f, Color.white); }

        public void Dust(Vector3 ground, float push, int count)
        {
            for (var i = 0; i < count; i++)
            {
                var b = Add(_art.puff, ground + new Vector3(Random.Range(-0.3f, 0.3f), 0.12f, 0), 0.22f, 0.55f, Random.Range(0.25f, 0.4f), Color.white, ViewMap.Order(ground.z) + 8);
                b.Velocity = new Vector3(push * Random.Range(0.5f, 1.3f) + Random.Range(-0.8f, 0.8f), Random.Range(0.5f, 1.3f), 0);
            }
        }

        /// <summary>A ring sweeping outward on the floor to the real reach of a spin attack.</summary>
        public void Whirl(Vector3 ground, float reach, int pulse, Color color)
        {
            color.a = 0.95f;
            var b = Add(_art.playerRing, ground, reach * 0.7f, reach * 2.1f, 0.24f, color, ViewMap.ShadowOrder + 4);
            b.Flat = true;
            b.Renderer.transform.rotation = ViewMap.Flat;
            Spray(_art.sparkle, ground + Vector3.up * 0.7f, 3, 0.4f, 4.5f, Color.white);
            Dust(ground, pulse % 2 == 0 ? 1.5f : -1.5f, 1);
        }

        public void Sparkles(Vector3 at, int count, Color color) => Spray(_art.sparkle, at, count, 0.45f, 3f, color);

        public void Hearts(Vector3 at)
        {
            for (var i = 0; i < 4; i++)
            {
                var b = Add(_art.heart, at + new Vector3(Random.Range(-0.6f, 0.6f), 0, 0), 0.4f, 0.15f, Random.Range(0.5f, 0.8f), Color.white);
                b.Velocity = Vector3.up * Random.Range(1.2f, 2.2f);
            }
        }

        public void Ultimate(Vector3 at, Color color)
        {
            for (var i = 0; i < 3; i++) Add(_art.playerRing, at, 1f + i, 16f + i * 3f, 0.45f + i * 0.1f, color, ViewMap.ShadowOrder + 6);
            // Behind everyone: this is the hero's big moment, so the hero has to be visible.
            Add(_art.hitStar, at, 3f, 10f, 0.4f, new Color(1f, 1f, 1f, 0.8f), ViewMap.ShadowOrder + 5);
            Spray(_art.sparkle, at, 26, 1.1f, 13f, Color.white);
            Spray(_art.hitStar, at, 10, 0.9f, 10f, Color.white);
        }

        public void Step(float dt)
        {
            foreach (var b in _bits)
            {
                if (!b.Renderer.enabled) continue;
                b.Age += dt;
                if (b.Age >= b.Life) { b.Renderer.enabled = false; continue; }
                b.Velocity += Vector3.down * b.Fall * dt;
                b.Renderer.transform.position += b.Velocity * dt;
                if (!b.Flat) b.Renderer.transform.Rotate(0, 0, b.Spin * dt);
                Apply(b);
            }
        }

        private static void Apply(Bit b)
        {
            var t = b.Age / b.Life;
            var size = Mathf.Lerp(b.From, b.To, 1f - (1f - t) * (1f - t));
            var c = b.Color; c.a *= Mathf.Clamp01((1f - t) * 2.5f);
            b.Renderer.color = c;
            var s = size / Mathf.Max(0.01f, b.Renderer.sprite.bounds.size.y);
            b.Renderer.transform.localScale = new Vector3(s, s, 1f);
        }
    }
}

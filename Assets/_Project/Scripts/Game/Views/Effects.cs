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
        }

        private readonly Transform _parent;
        private readonly ArtSet _art;
        private readonly List<Bit> _bits = new List<Bit>();

        public Effects(Transform parent, ArtSet art) { _parent = parent; _art = art; }

        private static Material _behind;

        /// <summary>The big rings behind everybody must not leave their depth, or they would cut holes into the props that are drawn after them.</summary>
        internal static Material Behind(Material cutout)
        {
            if (_behind != null) return _behind;
            _behind = new Material(cutout) { name = "Cutout Behind", hideFlags = HideFlags.DontSave };
            _behind.SetShaderPassEnabled("SRPDefaultUnlit", false);
            return _behind;
        }

        private Bit Add(Sprite sprite, Vector3 at, float from, float to, float life, Color color, int order = ViewMap.EffectOrder)
        {
            Bit b = null;
            foreach (var x in _bits) if (!x.Renderer.enabled) { b = x; break; }
            if (b == null) _bits.Add(b = new Bit { Renderer = Draw.Sprite(_parent, "Effect", sprite, _art.cutout, order, color) });
            b.Renderer.sharedMaterial = order < ViewMap.ShadowOrder + 1000 || sprite == _art.puff || sprite == _art.chalkDust ? Behind(_art.cutout) : _art.cutout; // Clouds cover things, but never cut a window into them.
            b.Renderer.enabled = true; b.Renderer.sprite = sprite; b.Renderer.sortingOrder = order; b.Renderer.color = b.Color = color;
            b.Renderer.transform.SetPositionAndRotation(at, ViewMap.Upright * Quaternion.Euler(0, 0, Random.Range(-25f, 25f)));
            b.Age = 0; b.Life = life; b.From = from; b.To = to; b.Spin = 0; b.Fall = 0; b.Velocity = Vector3.zero;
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

        /// <summary>A meatball flies back: the biggest and yellowest star there is.</summary>
        public void Homerun(Vector3 at)
        {
            var yellow = new Color(1f, 0.90f, 0.25f);
            Add(_art.hitStar, at, 1.5f, 2.9f, 0.26f, yellow); Add(_art.playerRing, at, 0.6f, 3f, 0.24f, yellow);
            Spray(_art.sparkle, at, 9, 0.5f, 8f, yellow, 6f);
        }

        /// <summary>A frosty patch that melts on the floor.</summary>
        public void Frost(Vector3 ground)
        {
            if (_art.frost == null) return;
            var b = Add(_art.frost, ground + Vector3.up * 0.02f, 0.9f, 2.9f, 2.4f, Color.white, ViewMap.PuddleOrder + 200);
            b.Renderer.transform.rotation = ViewMap.Flat * Quaternion.Euler(0f, 0f, Random.Range(0f, 360f));
            Sparkles(ground + Vector3.up * 0.4f, 7, new Color(0.80f, 0.93f, 1f));
        }

        /// <summary>A hit that hurt but did not stagger: a star like any other, with a hard grey ring and chips flying off.</summary>
        public void Clank(Vector3 at)
        {
            var grey = new Color(0.66f, 0.70f, 0.78f);
            Add(_art.playerRing, at, 0.6f, 1.7f, 0.18f, grey);
            Add(_art.hitStar, at, 0.5f, 1.05f, 0.14f, Color.white);
            Spray(_art.square, at, 6, 0.16f, 6f, grey, 12f);
        }

        /// <summary>Little bits of paper or crayon that fly apart and drop.</summary>
        public void Bits(Vector3 at, Color[] colors, int count, float speed)
        {
            for (var i = 0; i < count; i++)
            {
                var b = Add(_art.square, at + new Vector3(Random.Range(-0.2f, 0.2f), Random.Range(-0.1f, 0.2f), 0), Random.Range(0.1f, 0.2f), 0.07f, Random.Range(0.45f, 0.8f), colors[i % colors.Length]);
                b.Velocity = new Vector3(Random.Range(-1f, 1f) * speed, Random.Range(0.25f, 1.1f) * speed, 0);
                b.Spin = Random.Range(-700f, 700f); b.Fall = 14f;
            }
        }

        /// <summary>Head first into something solid: stars all round, dust and confetti.</summary>
        public void Bonk(Vector3 at, Vector3 ground)
        {
            Add(_art.hitStar, at, 1.4f, 2.8f, 0.28f, Color.white);
            Spray(_art.hitStar, at, 6, 0.7f, 6f, Color.white);
            Bits(at, StageView.Crayons, 16, 6f);
            Dust(ground, 0f, 8);
        }

        /// <summary>The boss loses its temper: dark rings spread behind everybody.</summary>
        public void Rage(Vector3 at)
        {
            var dark = new Color(0.30f, 0.14f, 0.42f);
            for (var i = 0; i < 3; i++) Add(_art.playerRing, at, 1f + i, 11f + i * 4f, 0.5f + i * 0.14f, dark, ViewMap.ShadowOrder + 6);
            Spray(_art.sparkle, at, 18, 0.9f, 10f, new Color(0.80f, 0.62f, 1f));
            Spray(_art.puff, at, 8, 0.9f, 5f, dark);
        }

        /// <summary>A soft burst in one colour, for chalk dust and ink.</summary>
        public void Splat(Vector3 at, Color color, int count)
        {
            Add(_art.puff, at, 0.4f, 1.1f, 0.3f, color);
            Spray(_art.puff, at, count, 0.4f, 3f, color, 5f);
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

        /// <summary>Thick white chalk dust: it puffs up, hangs in the air and settles slowly.</summary>
        public void Chalk(Vector3 ground, float push, int count)
        {
            for (var i = 0; i < count; i++)
            {
                var big = Random.Range(0.9f, 1.5f);
                var b = Add(_art.chalkDust != null ? _art.chalkDust : _art.puff, ground + new Vector3(Random.Range(-0.2f, 0.2f), Random.Range(0.15f, 0.4f), 0), big * 0.45f, big, Random.Range(0.6f, 1.0f), Color.white, ViewMap.Order(ground.z) + 8);
                b.Velocity = new Vector3(push * Random.Range(0.3f, 1.2f), Random.Range(0.3f, 1.0f), 0); b.Fall = 0.7f; b.Spin = Random.Range(-40f, 40f);
            }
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
                b.Renderer.transform.Rotate(0, 0, b.Spin * dt);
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

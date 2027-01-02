using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// One solid thing in the room. It is drawn in the same back to front order as the paper characters, so whoever walks behind
    /// it is behind it, and it can turn see-through. A model that is missing becomes a plain box, if it is known how big it should be.
    /// </summary>
    public sealed class Prop
    {
        private static readonly int ColorMapId = Shader.PropertyToID("_BaseMap"), BumpMapId = Shader.PropertyToID("_BumpMap"), TintId = Shader.PropertyToID("_BaseColor"), KindId = Shader.PropertyToID("_Kind"), FloorYId = Shader.PropertyToID("_FloorY");
        private static readonly List<Material> Slots = new List<Material>();

        public readonly GameObject Go;
        private readonly Renderer[] _renderers;
        private readonly MaterialPropertyBlock _block = new MaterialPropertyBlock();
        private Color _tint = Color.white;

        /// <summary>A photographed part of the level. Its light is in the picture, so only things that come and go throw a shadow of their own.</summary>
        public Prop(Transform parent, DioramaSet set, LevelPart part, int order)
        {
            Go = new GameObject(part.name);
            Go.transform.SetParent(parent, false);
            var ground = part.order == PartOrder.Ground;
            if (!StandIn.Needed(part.model, part.name)) Object.Instantiate(part.model, Go.transform, false);
            else if (part.size.x > 0f) Box(part.size);
            _renderers = Go.GetComponentsInChildren<Renderer>(true);
            foreach (var r in _renderers)
            {
                r.sharedMaterial = ground ? set.photoGround : part.clear ? set.photoCard : set.photo;
                r.shadowCastingMode = part.order == PartOrder.Loose ? UnityEngine.Rendering.ShadowCastingMode.TwoSided : UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            if (part.photo != null) _block.SetTexture(ColorMapId, part.photo);
            _block.SetFloat(KindId, ground ? 0f : part.clear ? 2f : 1f); _block.SetFloat(FloorYId, part.foot.y);
            Order = order; Tint = _tint;
        }

        /// <summary>Size is how big the model was made, and only used for the box that stands in for a missing one.</summary>
        public Prop(Transform parent, string name, DioramaSet set, PropArt art, int order, Vector3 size, bool shadows = true)
        {
            Go = new GameObject(name);
            Go.transform.SetParent(parent, false);
            if (StandIn.Needed(art.model, name)) Box(size); else Object.Instantiate(art.model, Go.transform, false);
            _renderers = Go.GetComponentsInChildren<Renderer>(true);
            foreach (var r in _renderers)
            {
                // The slots of the model are named after the finishes.
                r.GetSharedMaterials(Slots);
                // A slot with any other name keeps the material of the model.
                for (var i = 0; i < Slots.Count; i++) Slots[i] = Finish(set, art.Missing ? "Matte" : Slots[i] != null ? Slots[i].name : "") ?? Slots[i];
                r.sharedMaterials = Slots.ToArray();
                r.shadowCastingMode = shadows ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            if (art.color != null) _block.SetTexture(ColorMapId, art.color);
            if (art.bumps != null) _block.SetTexture(BumpMapId, art.bumps);
            Order = order; Tint = _tint;
        }

        private void Box(Vector3 size)
        {
            var box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Object.Destroy(box.GetComponent<Collider>());
            box.transform.SetParent(Go.transform, false);
            box.transform.localScale = size; box.transform.localPosition = new Vector3(0f, size.y * 0.5f, 0f);
            _tint = Color.HSVToRGB(Mathf.Repeat(Go.name.Length * 0.19f, 1f), 0.35f, 0.8f);
        }

        private static Material Finish(DioramaSet set, string slot)
        {
            var i = System.Array.IndexOf(DioramaSet.FinishNames, slot);
            return i >= 0 && i < set.finishes.Length && set.finishes[i] != null ? set.finishes[i] : null;
        }

        /// <summary>The same thing in other colours.</summary>
        public Texture2D Colors { set { if (value == null) return; _block.SetTexture(ColorMapId, value); foreach (var r in _renderers) r.SetPropertyBlock(_block); } }

        public int Order { set { foreach (var r in _renderers) r.sortingOrder = value; } }

        /// <summary>Its colour is multiplied by this. Alpha makes it see-through.</summary>
        public Color Tint
        {
            get => _tint;
            set { _tint = value; _block.SetColor(TintId, value); foreach (var r in _renderers) r.SetPropertyBlock(_block); }
        }

        /// <summary>How high the floor below it is, for the light that falls on it.</summary>
        public float Floor { set { _block.SetFloat(FloorYId, value); foreach (var r in _renderers) r.SetPropertyBlock(_block); } }

        /// <summary>A piece of floor that moves, such as a conveyor belt. The sun stays where it is while the floor slides through it.</summary>
        public void Slides() { _block.SetFloat(KindId, 3f); foreach (var r in _renderers) r.SetPropertyBlock(_block); }

        public bool Visible { set { if (Go.activeSelf != value) Go.SetActive(value); } }

        public void Place(Vector3 foot, Quaternion turn, Vector3 scale) { Go.transform.localPosition = foot; Go.transform.localRotation = turn; Go.transform.localScale = scale; }
        public void Place(Vector3 foot) => Place(foot, Quaternion.identity, Vector3.one);
    }
}

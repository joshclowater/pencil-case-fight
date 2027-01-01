using System;
using System.Reflection;

namespace PencilCase.Game.Web
{
    /// <summary>
    /// The place of one piece of art inside GameConfig, such as "art/diorama/level/12/photo": names of fields, and numbers
    /// inside lists. WebBuild.cs takes art out with it and LateArt puts it back. Upper and lower case do not matter, because
    /// Unity writes the names inside its files in small letters.
    /// </summary>
    public static class ArtPath
    {
        public static object Get(object root, string path)
        {
            foreach (var step in path.Split('/'))
                root = root is Array list ? list.GetValue(int.Parse(step)) : Field(root, step).GetValue(root);
            return root;
        }

        public static void Set(object root, string path, object value)
        {
            var (owner, step) = Owner(root, path);
            if (owner is Array list) list.SetValue(value, int.Parse(step)); else Field(owner, step).SetValue(owner, value);
        }

        public static Type Kind(object root, string path)
        {
            var (owner, step) = Owner(root, path);
            return owner is Array list ? list.GetType().GetElementType() : Field(owner, step).FieldType;
        }

        private static (object owner, string step) Owner(object root, string path)
        {
            var cut = path.LastIndexOf('/');
            return cut < 0 ? (root, path) : (Get(root, path.Substring(0, cut)), path.Substring(cut + 1));
        }

        private static FieldInfo Field(object owner, string name) =>
            owner.GetType().GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.IgnoreCase) ?? throw new ArgumentException(owner.GetType().Name + " has no " + name);
    }
}

mergeInto(LibraryManager.library, {
  // The page draws the pencil: see pencilCaseLoading in Assets/WebGLTemplates/PencilCase/index.html.
  PencilCaseLoading: function (show, progress, trouble, cover) {
    if (window.pencilCaseLoading) window.pencilCaseLoading(!!show, progress, !!trouble, !!cover);
  }
});

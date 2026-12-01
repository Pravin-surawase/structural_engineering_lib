/* Render Arithmatex output on initial and instant Material page loads. */
document$.subscribe(() => {
  if (!window.renderMathInElement) {
    return;
  }

  document.querySelectorAll(".arithmatex").forEach((formula) => {
    window.renderMathInElement(formula, {
      delimiters: [
        { left: "\\(", right: "\\)", display: false },
        { left: "\\[", right: "\\]", display: true }
      ],
      throwOnError: false
    });
  });
});

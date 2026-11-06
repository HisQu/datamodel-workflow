// Happy DOM 21 has no FontFaceSet; browsers and TS DOM types guarantee document.fonts.
if (typeof document !== "undefined") {
  Object.defineProperty(document, "fonts", {
    configurable: true,
    value: Object.assign(new EventTarget(), { ready: Promise.resolve() }),
  });
}

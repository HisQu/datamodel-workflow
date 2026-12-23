import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import ProblemFold from "./ProblemFold";

const fold = (holdsProblem: boolean) =>
  renderToStaticMarkup(
    createElement(ProblemFold, {
      title: "Werkzeuge",
      holdsProblem,
      children: createElement("p", null, "Grenzen ohne Wert"),
    }),
  );

it("keeps what a newcomer needs later folded, its title still shown", () => {
  const markup = fold(false);
  expect(markup).toContain("Werkzeuge");
  expect(markup).not.toContain("Grenzen ohne Wert");
});

it("opens by itself while the check finds a problem in it", () => {
  expect(fold(true)).toContain("Grenzen ohne Wert");
});

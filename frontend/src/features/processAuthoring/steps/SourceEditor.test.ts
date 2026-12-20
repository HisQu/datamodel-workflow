import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import i18n from "../../../i18n";
import SourceEditor from "./SourceEditor";
import { newStepDefinition } from "./stepDefinitions";

// Spec: vocabulary review row 16 names the author's input by its declared label,
// independently of the placeholder and the internal input key.
it.each([
  ["en", "Input: Interview notes"],
  ["de", "Eingabe: Gesprächsnotizen"],
])("names an authored input by its declared label (%s)", async (language, expected) => {
  await i18n.changeLanguage(language);
  const definition = {
    ...newStepDefinition("agent", "Draft an outline"),
    declared_inputs: [{ name: "notes_key", label: "Interview notes", description: "", accepts: [], required: true }],
    translations: {
      de: { name: "Draft an outline", description: "", input_labels: { notes_key: "Gesprächsnotizen" } },
    },
  };
  const text = renderToStaticMarkup(
    createElement(SourceEditor, {
      label: "{prompt_notes}",
      slotName: "prompt_notes",
      definition,
      source: { source: "input", input: "notes_key" },
      slot: { accepts: ["text"], required: true },
      options: {
        projectId: "fictional",
        items: [],
        mainVersion: null,
        catalogue: {
          status: "loaded",
          value: { selectors: [], valueKinds: [], compactionMethods: [], dmwTools: [], builtInTools: [] },
        },
        talkSteps: { status: "loaded", value: [] },
      },
      accepts: null,
      optional: false,
      onChange: () => undefined,
    }),
  ).replace(/<[^>]+>/g, "");
  expect(text).toContain(expected);
  expect(text).not.toContain("Input: notes_key");
});

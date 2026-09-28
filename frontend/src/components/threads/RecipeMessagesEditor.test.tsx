import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import RecipeMessagesEditor from "./RecipeMessagesEditor";
import { RecipeMessage } from "../../threads/recipes";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../source/SourceSuggestions", () => ({ __esModule: true,
  default: ({ children, open, query, onSelect }: any) => {
    const React = require("react");
    const current = { project_id: "p", corpus_id: "c", document_id: "trial-import-b",
      revision: "c".repeat(64), text_sha256: "d".repeat(64) };
    return React.createElement("div", {}, children({ comboboxProps: {}, handleKeyDown: () => {} }),
      open && React.createElement("button", { onClick: () => onSelect({ document_id: current.document_id,
        current, preview: "Record" }) }, `source:${query}`));
  },
}));
jest.mock("../source/SourceRevisionPicker", () => ({ __esModule: true,
  default: ({ onSelect, onCancel }: any) => {
    const React = require("react");
    return React.createElement("div", {},
      React.createElement("button", { onClick: () => onSelect({ project_id: "p", corpus_id: "c",
        document_id: "trial-import-b", revision: "a".repeat(64), text_sha256: "b".repeat(64) }) }, "choose-old"),
      React.createElement("button", { onClick: onCancel }, "cancel-source"));
  },
}));

test("messages can change role, order, and insert examples at the textarea caret", () => {
  function Harness() {
    const [messages, setMessages] = React.useState<RecipeMessage[]>([
      { role: "system", template: "First" }, { role: "user", template: "Then now" },
    ]);
    return <RecipeMessagesEditor messages={messages} busy={false} onChange={setMessages} />;
  }
  render(<Harness />);
  fireEvent.change(screen.getAllByLabelText("threads.recipeMessageRole")[1], { target: { value: "developer" } });
  fireEvent.click(screen.getAllByRole("button", { name: "threads.recipeMoveMessageUp" })[1]);
  const textareas = screen.getAllByRole("textbox") as HTMLTextAreaElement[];
  expect(textareas[0].value).toBe("Then now");
  expect((screen.getAllByLabelText("threads.recipeMessageRole")[0] as HTMLSelectElement).value).toBe("developer");
  textareas[0].focus(); textareas[0].setSelectionRange(5, 5);
  fireEvent.select(textareas[0]);
  fireEvent.change(screen.getByRole("combobox", { name: "threads.recipeInsertMessageMarker" }),
    { target: { value: "examples.annotation" } });
  fireEvent.change(screen.getByLabelText("threads.recipeExampleCount"), { target: { value: "3" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInsert" }));
  expect((screen.getAllByRole("textbox") as HTMLTextAreaElement[])[0].value).toBe("Then {examples.annotation:3}now");
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeAddMessage" }));
  expect(screen.getAllByLabelText("threads.recipeMessageRole")).toHaveLength(3);
  fireEvent.click(screen.getAllByRole("button", { name: "threads.recipeRemoveMessage" })[2]);
  expect(screen.getAllByLabelText("threads.recipeMessageRole")).toHaveLength(2);
});

test("@prefix selects an exact old revision and cancel leaves original text intact", () => {
  const onMaterialSelect = jest.fn();
  function Harness() {
    const [messages, setMessages] = React.useState<RecipeMessage[]>([{ role: "user", template: "Use @tri" }]);
    return <RecipeMessagesEditor messages={messages} busy={false} onChange={setMessages}
      onMaterialSelect={(ref, index, from, to, expected, template) => {
        onMaterialSelect(ref, index, from, to, expected, template);
        setMessages(current => current.map((message, position) => position === index ? { ...message,
          template: message.template.slice(0, from) + "{material.material_1}" + message.template.slice(to) } : message));
      }} />;
  }
  render(<Harness />);
  const textarea = screen.getByRole("textbox") as HTMLTextAreaElement;
  act(() => textarea.focus());
  textarea.setSelectionRange(7, 7); fireEvent.select(textarea);
  textarea.setSelectionRange(8, 8); fireEvent.select(textarea);
  expect(screen.getByRole("button", { name: "source:tri" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "source:tri" }));
  expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("Use @tri");
  fireEvent.click(screen.getByRole("button", { name: "cancel-source" }));
  expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("Use @tri");
  textarea.setSelectionRange(7, 7); fireEvent.select(textarea);
  textarea.setSelectionRange(8, 8); fireEvent.select(textarea);
  fireEvent.click(screen.getByRole("button", { name: "source:tri" }));
  fireEvent.click(screen.getByRole("button", { name: "choose-old" }));
  expect(onMaterialSelect).toHaveBeenCalledWith(expect.objectContaining({ revision: "a".repeat(64) }),
    0, 4, 8, "@tri", "Use @tri");
  expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("Use {material.material_1}");
});

test("source suggestions accept Unicode and slash IDs without changing the typed prefix", () => {
  const value = "See @Ä/82";
  render(<RecipeMessagesEditor messages={[{ role: "user", template: value }]} busy={false}
    onChange={jest.fn()} onMaterialSelect={jest.fn()} />);
  const textarea = screen.getByRole("textbox") as HTMLTextAreaElement;
  act(() => textarea.focus());
  textarea.setSelectionRange(value.length, value.length);
  fireEvent.select(textarea);
  expect(screen.getByRole("button", { name: "source:Ä/82" })).toBeTruthy();
  expect(textarea.value).toBe(value);
});

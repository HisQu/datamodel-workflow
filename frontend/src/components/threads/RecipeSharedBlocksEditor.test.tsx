import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { RecipeSet, recipeApi } from "../../threads/recipes";
import RecipeSharedBlocksEditor from "./RecipeSharedBlocksEditor";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../threads/recipes", () => ({ ...jest.requireActual("../../threads/recipes"), recipeApi: jest.fn() }));

const source = { repository: "HisQu/test", path: "prompts/personal/alice/shared.yaml",
  commit_sha: "b".repeat(40), scope: "personal" as const, owner_id: "alice" };
const recipe: RecipeSet = { schema_version: 2, id: "recipient", stages: [
  { id: "cqs", parser: "cq", validator: "cq", messages: [{ role: "user", template: "{intent}" }] },
] };
const personal = jest.fn();

beforeEach(() => {
  jest.clearAllMocks();
  (recipeApi as jest.Mock).mockReturnValue({ personal });
  personal.mockResolvedValue({ source, prompt_set: { ...recipe, blocks: { policy: "Exact pinned policy" } } });
  Object.defineProperty(global, "TextEncoder", { configurable: true, value: require("util").TextEncoder });
  Object.defineProperty(global, "crypto", { configurable: true, value: { subtle: {
    digest: jest.fn(async (_algorithm: string, bytes: Uint8Array) =>
      Uint8Array.from(require("crypto").createHash("sha256").update(bytes).digest()).buffer),
  } } });
});

test("existing recipe chooser pins full immutable source and content hash without copying text", async () => {
  const onChange = jest.fn();
  render(<RecipeSharedBlocksEditor api={{} as ApiClient} task="datamodel" ownerId="alice" recipe={recipe}
    busy={false} catalogue={[{ set_id: "shared", commit_sha: source.commit_sha }]} onChange={onChange} />);
  fireEvent.change(screen.getByLabelText("threads.recipeSavedBrowse"), { target: { value: "shared" } });
  await screen.findByLabelText("threads.recipeTextComponents");
  expect(personal).toHaveBeenCalledWith("datamodel", "alice", "shared", source.commit_sha);
  fireEvent.change(screen.getByLabelText("threads.recipeTextComponents"), { target: { value: "policy" } });
  expect(screen.getByText("Exact pinned policy")).not.toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.recipePinSharedBlock" }));
  await waitFor(() => expect(onChange).toHaveBeenCalledTimes(1));
  const result = onChange.mock.calls[0][0] as RecipeSet;
  expect(result.blocks).toBeUndefined();
  expect(result.block_sources?.policy).toEqual({ source, block_id: "policy",
    sha256: require("crypto").createHash("sha256").update("Exact pinned policy").digest("hex") });
});

test("a referenced block cannot be removed and aliases cannot replace inline components", async () => {
  const value: RecipeSet = { ...recipe, blocks: { policy: "Existing inline" },
    block_sources: { shared_policy: { source, block_id: "policy", sha256: "c".repeat(64) } },
    stages: [{ ...recipe.stages[0], feedback: [{ role: "user", template: "{block.shared_policy} {issues}" }] }] };
  render(<RecipeSharedBlocksEditor api={{} as ApiClient} task="datamodel" ownerId="alice" recipe={value}
    busy={false} catalogue={[{ set_id: "shared", commit_sha: source.commit_sha }]} onChange={jest.fn()} />);
  expect((screen.getByRole("button", { name: "threads.recipeRemoveComponent" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("threads.recipeSavedBrowse"), { target: { value: "shared" } });
  await screen.findByLabelText("threads.recipeTextComponents");
  fireEvent.change(screen.getByLabelText("threads.recipeTextComponents"), { target: { value: "policy" } });
  expect((screen.getByRole("button", { name: "threads.recipePinSharedBlock" }) as HTMLButtonElement).disabled).toBe(true);
});

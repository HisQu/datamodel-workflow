import { describe, expect, it } from "vitest";
import type { ArtifactContent } from "../../../../api/content/authoring/processContentDecoders";
import { withDocumentView } from "./documentViewChoice";

const BINDINGS: ArtifactContent = {
  kind: "artifact",
  name: "Bindings",
  media_type: "application/json",
  schema: "dmw-bindings/1",
  derived_from: [],
  content: {
    module: "project",
    libraries: { "library-a": "collection@commit" },
    roles: { label_list: "labels", abox_view: "old-view" },
  },
};

describe("the Document view setting writes only the abox_view role of the bindings (document-view.md DV-2)", () => {
  it("binds the chosen view and keeps every other binding as it is", () => {
    // Spec: DV-2: the choice writes the existing abox_view role in dmw-bindings/1; no other store, no other change.
    expect(withDocumentView(BINDINGS, "new-view", "Project bindings")).toEqual({
      ...BINDINGS,
      content: {
        module: "project",
        libraries: { "library-a": "collection@commit" },
        roles: { label_list: "labels", abox_view: "new-view" },
      },
    });
    // clears the role for the generic view, and a project without bindings gets its first ones.
    // Spec: DV-2: Generic clears the role; no binding is a normal state.
    expect(withDocumentView(BINDINGS, null, "Project bindings").content).toEqual({
      module: "project",
      libraries: { "library-a": "collection@commit" },
      roles: { label_list: "labels" },
    });
    expect(withDocumentView(null, "view", "Project bindings")).toEqual({
      kind: "artifact",
      name: "Project bindings",
      media_type: "application/json",
      schema: "dmw-bindings/1",
      derived_from: [],
      content: { module: "project", roles: { abox_view: "view" } },
    });
  });
});

import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import React from "react";
import { useAuth } from "../../auth/AuthContext";
import OntologyReviewDialog from "./OntologyReviewDialog";

jest.mock("../../auth/AuthContext", () => ({
  useAuth: jest.fn(),
}));

jest.mock("react-i18next", () => {
  const translate = (key: string) => key;
  return {
    useTranslation: () => ({ t: translate }),
  };
});

jest.mock("../ui/ModalShell", () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));

jest.mock("../ConfirmDialog", () => ({
  __esModule: true,
  default: () => null,
}));

jest.mock("./review/OntologyReviewPanel", () => ({
  __esModule: true,
  default: ({
    onApplyMerge,
    onCloseWithCleanup,
    allDecisionsComplete,
  }: {
    onApplyMerge: () => void;
    onCloseWithCleanup: () => void;
    allDecisionsComplete: boolean;
  }) => (
    <div>
      <button disabled={!allDecisionsComplete} onClick={onApplyMerge}>
        apply merge
      </button>
      <button onClick={onCloseWithCleanup}>close review</button>
    </div>
  ),
}));

const mockedUseAuth = useAuth as jest.MockedFunction<typeof useAuth>;

describe("OntologyReviewDialog merge lifecycle", () => {
  it("closes before refreshing and never deletes an applied ontology", async () => {
    const fetchJSON = jest
      .fn()
      .mockResolvedValueOnce({
        success: true,
        data: {
          regest_id: "10100004",
          version: "1.15.0",
          target_ontology_version: "1.15.0",
          explanation: "",
          prompts: { system: "", user: "" },
          tbox: "",
          abox: "",
          rows: [
            {
              source: {
                iri: "http://example.org/Source",
                label: "Source",
                entity_type: "class",
                labels: ["Source"],
                alt_labels: [],
                definitions: [],
                superclasses: [],
                subproperties: [],
                domains: [],
                ranges: [],
                merge_fields: [],
                triples: [],
                turtle: ":Source a owl:Class .",
              },
              suggestion: {
                operation: "add",
                target_iri: null,
                confidence: {
                  total: 0,
                  lexical: 0,
                  synonym: 0,
                  structural: null,
                  explanation: "",
                },
                rationale: "",
              },
              candidates: [],
            },
          ],
          review_entity_count: 1,
          broad_snippet_entity_count: 1,
        },
      })
      .mockResolvedValueOnce({
        success: true,
        status: "applied",
        can_apply: true,
        patch: {
          entity_mappings: {},
          added_entities: [],
          rejected_entities: [],
          staged_additions_count: 0,
          staged_removals_count: 0,
          staged_additions: [],
          staged_removals: [],
        },
        conflicts: [],
        snippet_persisted: true,
      });
    mockedUseAuth.mockReturnValue({
      accessToken: null,
      permissionLevel: 1,
      isAuthenticated: true,
      authInitialized: true,
      login: jest.fn(),
      register: jest.fn(),
      logout: jest.fn(),
      fetchJSON,
    } as unknown as ReturnType<typeof useAuth>);
    const calls: string[] = [];

    render(
      <OntologyReviewDialog
        isOpen={true}
        onClose={() => calls.push("close")}
        regestId="10100004"
        version="1.15.0"
        onApplied={async () => {
          calls.push("refresh");
        }}
      />
    );

    await waitFor(() => expect(fetchJSON).toHaveBeenCalledTimes(1));
    const applyButton = screen.getByText("apply merge") as HTMLButtonElement;
    await waitFor(() => expect(applyButton.disabled).toBe(false));
    fireEvent.click(applyButton);
    await waitFor(() => expect(calls).toEqual(["close", "refresh"]));

    fireEvent.click(screen.getByText("close review"));
    await waitFor(() => expect(fetchJSON).toHaveBeenCalledTimes(2));
    expect(calls).toEqual(["close", "refresh", "close"]);
  });
});

import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import { MemoryRouter, useLocation } from "react-router-dom";
import App from "./App";

jest.mock("react-router-dom", () => {
  global.TextEncoder = require("util").TextEncoder;
  global.TextDecoder = require("util").TextDecoder;
  return jest.requireActual("react-router");
});

const mockFetchJSON = jest.fn();
jest.mock("./auth/AuthContext", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => children,
  useAuth: () => ({ isAuthenticated: true, fetchJSON: mockFetchJSON, logout: jest.fn() }),
}));
jest.mock("./ontologyBranch/OntologyBranchContext", () => ({
  DEFAULT_ONTOLOGY_BRANCH: "main",
  OntologyBranchProvider: ({ children }: { children: React.ReactNode }) => children,
  useOntologyBranch: () => ({ activeBranch: "main" }),
}));
jest.mock("./hooks/useGlobalRegestNavigation", () => ({
  useGlobalRegestNavigation: () => ({}),
}));
jest.mock("./components/auth/LoginForm", () => () => null);
jest.mock("./components/auth/AuthCubeShell", () => () => null);
jest.mock("./auth/Verify", () => () => null);
jest.mock("./auth/ForgotPassword", () => () => null);
jest.mock("./auth/ResetPassword", () => () => null);
jest.mock("./components/auth/Profile", () => () => null);
jest.mock("./components/Drawer", () => ({
  __esModule: true,
  default: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));
jest.mock("./components/MainContent", () => ({
  __esModule: true,
  default: ({ onAnnotationLabelClick }: { onAnnotationLabelClick: (label: string) => void }) => (
    <div>
      <button onClick={() => onAnnotationLabelClick("Person")}>Person span</button>
      <button onClick={() => onAnnotationLabelClick("Ort")}>Ort span</button>
    </div>
  ),
}));
jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});
jest.mock("./components/ontology/TtlMonacoEditor", () => () => null);

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="url">{location.search}</output>;
}

const rootIri = "http://www.w3.org/2002/07/owl#Thing";
const personIri = "https://hisqu.de/fco#Person";
const placeIri = "https://hisqu.de/fco#Place";
const entity = (iri: string, label: string, parents: string[], children: string[]) => ({
  iri, type: "classes", label: [{ value: label }], definition: [],
  parents, children, domain: [], range: [],
});

beforeEach(() => {
  HTMLElement.prototype.scrollIntoView = jest.fn();
  window.localStorage.clear();
  mockFetchJSON.mockReset();
  mockFetchJSON.mockImplementation(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path.includes("/api/regests/metadata")) return {
      items: [{ id: "10100001", type: "ontology", version: "0.2.0" }],
      total: 1, page: 1, page_size: 20, has_next: false,
    };
    if (path.includes("/api/regest/10100001")) return {
      success: true,
      type: "ontology",
      data: {
        full_text: "Abardus Alamannus Moravie",
        header: { text: "Abardus Alamannus", entities: [{ type: "Person", value: "Abardus Alamannus", start: 0, end: 17 }] },
        subentries: { 0: { text: "marchionis Moravie", entities: [
          { type: "Person", value: "marchionis", start: 0, end: 10 },
          { type: "Ort", value: "Moravie", start: 11, end: 18 },
        ] } },
        ontology: { version: "0.2.0", explanation: "", tbox: "", abox: "", annotation_versions: [] },
      },
    };
    if (path.includes("/api/github_ontology/tags")) return {
      success: true, tags: [{ name: "v0.2.0", commit: "test" }],
    };
    if (path.includes("/api/github_ontology/manifest")) return { success: true, files: [] };
    if (path.includes("/api/github_ontology/viewer/")) return {
      success: true, version: "main_v0.2.0",
      files: [{
        id: "all", label: "all", filename: "all-files.ttl", raw_ttl: "ttl",
        model: {
          source: { branch: "main", version: "main_v0.2.0:all", ttlSha256: "test", classification: "explicit_normalized", warnings: [] },
          entitiesByType: {
            classes: [
              entity(rootIri, "owl:Thing", [], [personIri, placeIri]),
              entity(personIri, "Person", [rootIri], []),
              entity(placeIri, "Ort", [rootIri], []),
            ],
            objectProperties: [], dataProperties: [], annotationProperties: [],
          },
        },
      }],
    };
    throw new Error(`Unexpected request: ${path}`);
  });
});

test.each([
  { selections: [["Person", personIri], ["Ort", placeIri], ["Person", personIri]] },
  { selections: [["Ort", placeIri], ["Person", personIri], ["Ort", placeIri]] },
])("App follows successive span clicks in a mounted split viewer", async ({ selections }) => {
  render(<MemoryRouter initialEntries={["/app?rid=10100001&type=ontology"]}>
    <LocationProbe />
    <App />
  </MemoryRouter>);

  await screen.findByRole("button", { name: "Person span" });
  for (const [label, iri] of selections) {
    fireEvent.click(screen.getByRole("button", { name: `${label} span` }));
    await waitFor(() => {
      const params = new URLSearchParams(screen.getByTestId("url").textContent!);
      expect(params.get("ontology_entity_iri")).toBe(iri);
      expect(params.has("ontology_entity_label")).toBe(false);
    });
    expect(screen.getByRole("heading", { name: label })).toBeInTheDocument();
  }
});

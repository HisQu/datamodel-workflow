import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import Profile from "./Profile";

const mockSavePortrait = jest.fn();
const mockRemovePortrait = jest.fn();
const mockAuth = {
  account: { id: "owner-a", username: "Ada", email: "ada@example.test", email_verified: true,
    permission_level: 1, portrait_data_url: "data:image/jpeg;base64,AAA" },
  userId: "owner-a", authInitialized: true, isAuthenticated: true,
  accountLoadFailed: false, savePortrait: mockSavePortrait, removePortrait: mockRemovePortrait,
  fetchJSON: jest.fn(), logout: jest.fn(),
};
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => mockAuth }));
jest.mock("react-router-dom", () => ({ useNavigate: () => jest.fn(),
  useLocation: () => ({ pathname: "/app/profile", search: "" }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("./ConnectionsPanel", () => () => <div>Connections</div>);
jest.mock("./LocalRunnerPanel", () => () => <div>Runner</div>);

beforeEach(() => {
  mockSavePortrait.mockReset(); mockRemovePortrait.mockReset();
});

test("Profile offers keyboard-accessible upload and removal for the shared portrait", async () => {
  mockSavePortrait.mockResolvedValue(undefined);
  mockRemovePortrait.mockResolvedValue(undefined);
  render(<Profile embedded />);
  expect(screen.getByRole("img", { name: "profile.portraitAlt" })).toBeTruthy();
  fireEvent.change(screen.getByLabelText("profile.portraitUpload"), {
    target: { files: [new File(["image"], "portrait.png", { type: "image/png" })] },
  });
  await waitFor(() => expect(mockSavePortrait).toHaveBeenCalledTimes(1));
  await waitFor(() => expect((screen.getByRole("button", { name: "profile.portraitRemove" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "profile.portraitRemove" }));
  await waitFor(() => expect(mockRemovePortrait).toHaveBeenCalledTimes(1));
});

test("server validation detail is visible after an invalid upload", async () => {
  mockSavePortrait.mockRejectedValue(new Error("HTTP 422: Unsupported image"));
  render(<Profile embedded />);
  fireEvent.change(screen.getByLabelText("profile.portraitUpload"), {
    target: { files: [new File(["not an image"], "portrait.png", { type: "image/png" })] },
  });
  expect((await screen.findByText("HTTP 422: Unsupported image")).textContent).toContain("Unsupported image");
});

test("known image policy codes become actionable upload guidance", async () => {
  mockSavePortrait.mockRejectedValue(new Error("HTTP 413: portrait_dimensions_too_large"));
  render(<Profile embedded />);
  fireEvent.change(screen.getByLabelText("profile.portraitUpload"), {
    target: { files: [new File(["image"], "portrait.png", { type: "image/png" })] },
  });
  expect(await screen.findByText("profile.portraitTooLarge")).toBeTruthy();
});

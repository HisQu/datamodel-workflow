import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { IRegestaEntry } from "../types/regestTypes";
import RecordWorkspace from "./RecordWorkspace";

jest.mock("./MainContent", () => ({ __esModule: true, default: ({ onOpenThreads }: {
  onOpenThreads: (id: string, create?: boolean) => void;
}) => <><button onClick={() => onOpenThreads("RG-1")}>Threads</button>
  <button onClick={() => onOpenThreads("RG-1", true)}>Generate in thread</button></> }));
jest.mock("./threads/RecordThreadsPanel", () => ({ __esModule: true, default: () => null }));

test("record workspace opens the preselected annotation composer through the existing thread route", () => {
  const record: IRegestaEntry = { id: "RG-1_v2", type: "annotated", regesta: {
    regest_type: "annotated", full_text: "A record", header: { text: "A record" },
  } };
  const onOpenThread = jest.fn();
  render(<RecordWorkspace regestaEntry={record} onOpenThread={onOpenThread} />);
  fireEvent.click(screen.getByText("Generate in thread"));
  expect(onOpenThread).toHaveBeenCalledWith("RG-1", null, true);
  fireEvent.click(screen.getByText("Threads"));
  expect(onOpenThread).toHaveBeenCalledWith("RG-1", null, undefined);
});

import { useEffect, useRef, useState } from "react";
import { addReportImage } from "../../api/issueReportsApi";
import { toUiError, type UiError } from "../../errors/uiError";
import { fittedPicture } from "../../shared/images/pictures";

/** The server's limit per report (`MAXIMUM_IMAGES_PER_ISSUE`); it refuses the rest itself. */
export const MAXIMUM_REPORT_PICTURES = 5;
/** Sharp enough to read a screenshot of a wide screen, small enough to send quickly. */
const LONGEST_SIDE = 1920;

export interface ReportPicture {
  readonly key: string;
  readonly picture: Blob;
  /** Its preview's address, released when it is removed or the form closes. */
  readonly src: string;
  readonly sent: boolean;
  readonly failure: UiError | null;
}

export interface RefusedPicture {
  readonly name: string;
  readonly reason: "unreadable" | "tooMany";
}

/**
 * The pictures of one problem report (F13): each is shrunk in the browser as it is added, and
 * sent after the report, one request each, so the report is whole whatever happens to them.
 * A picture that failed stays listed with why, to be sent again. A picture holds its place
 * from the moment it is accepted, so the limit holds while pictures are still being prepared.
 */
export function useReportPictures() {
  const [pictures, setPictures] = useState<readonly ReportPicture[]>([]);
  const [refused, setRefused] = useState<readonly RefusedPicture[]>([]);
  const [preparing, setPreparing] = useState(0);
  /** Places held: listed pictures and those being prepared. */
  const taken = useRef(0);
  const addresses = useRef(new Set<string>());
  const closed = useRef(false);
  useEffect(() => {
    const open = addresses.current;
    closed.current = false;
    return () => {
      closed.current = true;
      for (const src of open) URL.revokeObjectURL(src);
    };
  }, []);

  const add = async (files: readonly File[]) => {
    const accepted = files.slice(0, Math.max(0, MAXIMUM_REPORT_PICTURES - taken.current));
    taken.current += accepted.length;
    // Each choice of pictures replaces what was said about the last.
    setRefused(files.slice(accepted.length).map((file) => ({ name: file.name, reason: "tooMany" as const })));
    setPreparing((count) => count + accepted.length);
    const unreadable: RefusedPicture[] = [];
    const added: ReportPicture[] = [];
    for (const file of accepted) {
      try {
        const picture = await fittedPicture(file, LONGEST_SIDE);
        if (closed.current) return;
        const src = URL.createObjectURL(picture);
        addresses.current.add(src);
        added.push({ key: crypto.randomUUID(), picture, src, sent: false, failure: null });
      } catch {
        taken.current -= 1;
        unreadable.push({ name: file.name, reason: "unreadable" });
      }
    }
    if (closed.current) return;
    setPreparing((count) => count - accepted.length);
    setRefused((current) => [...current, ...unreadable]);
    setPictures((current) => [...current, ...added]);
  };

  const remove = (key: string) => {
    const removed = pictures.find((picture) => picture.key === key);
    if (removed === undefined) return;
    URL.revokeObjectURL(removed.src);
    addresses.current.delete(removed.src);
    taken.current -= 1;
    setPictures((current) => current.filter((picture) => picture.key !== key));
  };

  /** Sends each picture not sent yet; whether all are sent now. */
  const send = async (issueId: string): Promise<boolean> => {
    let allSent = true;
    for (const picture of pictures.filter((listed) => !listed.sent)) {
      let outcome: Pick<ReportPicture, "sent" | "failure">;
      try {
        await addReportImage(issueId, picture.picture);
        outcome = { sent: true, failure: null };
      } catch (caught) {
        allSent = false;
        outcome = { sent: false, failure: toUiError(caught) };
      }
      setPictures((current) => current.map((listed) => (listed.key === picture.key ? { ...listed, ...outcome } : listed)));
    }
    return allSent;
  };

  return { pictures, preparing: preparing > 0, refused, add, remove, send };
}

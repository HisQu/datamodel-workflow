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
 * A picture that failed stays listed with why, to be sent again.
 */
export function useReportPictures() {
  const [pictures, setPictures] = useState<readonly ReportPicture[]>([]);
  const [refused, setRefused] = useState<readonly RefusedPicture[]>([]);
  const addresses = useRef(new Set<string>());
  useEffect(() => {
    const open = addresses.current;
    return () => { for (const src of open) URL.revokeObjectURL(src); };
  }, []);

  const add = async (files: readonly File[]) => {
    const added: ReportPicture[] = [];
    const refusals: RefusedPicture[] = [];
    for (const file of files) {
      if (pictures.length + added.length >= MAXIMUM_REPORT_PICTURES) {
        refusals.push({ name: file.name, reason: "tooMany" });
        continue;
      }
      try {
        const picture = await fittedPicture(file, LONGEST_SIDE);
        const src = URL.createObjectURL(picture);
        addresses.current.add(src);
        added.push({ key: crypto.randomUUID(), picture, src, sent: false, failure: null });
      } catch {
        refusals.push({ name: file.name, reason: "unreadable" });
      }
    }
    setRefused(refusals);
    setPictures((current) => [...current, ...added]);
  };

  const remove = (key: string) => {
    const removed = pictures.find((picture) => picture.key === key);
    if (removed === undefined) return;
    URL.revokeObjectURL(removed.src);
    addresses.current.delete(removed.src);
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

  return { pictures, refused, add, remove, send };
}

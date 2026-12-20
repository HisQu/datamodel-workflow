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
 * A picture that failed stays listed with why, to be sent again. Choices made at the same
 * time are prepared one after another, so each counts the places the last one left.
 */
export function useReportPictures() {
  const [pictures, setPictures] = useState<readonly ReportPicture[]>([]);
  const [refused, setRefused] = useState<readonly RefusedPicture[]>([]);
  const [preparing, setPreparing] = useState(0);
  /** Places held: listed pictures and the one being prepared. */
  const taken = useRef(0);
  const queue = useRef(Promise.resolve());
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

  const add = (files: readonly File[]) => {
    setPreparing((count) => count + files.length);
    queue.current = queue.current.then(() => prepare(files));
  };

  const prepare = async (files: readonly File[]) => {
    // Each choice of pictures replaces what was said about the last.
    setRefused([]);
    const refuse = (file: File, reason: RefusedPicture["reason"]) => {
      setRefused((current) => [...current, { name: file.name, reason }]);
    };
    for (const file of files) {
      if (taken.current >= MAXIMUM_REPORT_PICTURES) {
        refuse(file, "tooMany");
      } else {
        taken.current += 1;
        try {
          const picture = await fittedPicture(file, LONGEST_SIDE);
          if (closed.current) return;
          const src = URL.createObjectURL(picture);
          addresses.current.add(src);
          setPictures((current) => [
            ...current,
            { key: crypto.randomUUID(), picture, src, sent: false, failure: null },
          ]);
        } catch {
          taken.current -= 1;
          refuse(file, "unreadable");
        }
      }
      setPreparing((count) => count - 1);
    }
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
      setPictures((current) =>
        current.map((listed) => (listed.key === picture.key ? { ...listed, ...outcome } : listed)),
      );
    }
    return allSent;
  };

  return { pictures, preparing: preparing > 0, refused, add, remove, send };
}

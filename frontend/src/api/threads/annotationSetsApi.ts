import { enumMembers, type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson } from "../http/httpClient";
import { readArray, readInteger, readObject, readOneOf, readString } from "../http/jsonDecoding";
import type { ThreadBindings } from "./liveMessages";

/** Whether a Run may give an annotations input this set, as module B decides it (#230); only `fits` may be picked. */
export type AnnotationSetFit = ApiSchema<"AnnotationSetFit">;

const ANNOTATION_SET_FITS = enumMembers<AnnotationSetFit>({
  fits: true,
  not_accepted: true,
  other_label_list: true,
  before_cut_off: true,
  other_documents: true,
  superseded: true,
});

/** An annotation set on the Run's documents, and its fit. */
export interface AnnotationSetChoice {
  /** The set's version, `<item id>@<blob id>`: the value the input is given. */
  readonly reference: string;
  /** The document versions it annotates, `<item id>@<blob id>`. */
  readonly documents: readonly string[];
  /** The label list version it was made with, `<item id>@<blob id>`. */
  readonly labelList: string;
  readonly annotations: number;
  readonly fit: AnnotationSetFit;
}

/** The annotation sets a Run on `bindings` may give an annotations input, those that fit first. Writes nothing. */
export function listAnnotationSetChoices(
  projectId: string,
  bindings: ThreadBindings,
  signal?: AbortSignal,
): Promise<AnnotationSetChoice[]> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/threads/annotation-sets`,
    body: jsonBody({ bindings }),
    signal,
    decodeResponse: (body) =>
      readArray(readObject(body, "annotation set choices")["items"], "items", (item) => {
        const choice = readObject(item, "annotation set choice");
        return {
          reference: readString(choice, "reference"),
          documents: readArray(choice["documents"], "documents", (document) => readString({ document }, "document")),
          labelList: readString(choice, "label_list"),
          annotations: readInteger(choice, "annotations"),
          fit: readOneOf(choice, "fit", ANNOTATION_SET_FITS),
        };
      }),
  });
}

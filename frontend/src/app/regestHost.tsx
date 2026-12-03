/**
 * DMW as the host of the shared regest view (M4 P7): the view lives in its own repository and is pinned here under
 * `vendor/regest-view` (`just regest-view pin`). DMW hands it its parts, its words for terms and segments, and its stored
 * choices, once, as the app starts (App.tsx) and before every test (vite.config.ts), so every page that shows the view
 * or its cards finds them. What the view reads and what a reader does there are each page's own
 * (`features/sources/document/regest/TextWithStatements.tsx`).
 */
import { displayKeyOf, partitionDisplaySources } from "../api/content/documentSegments";
import { sentenceCase } from "../api/content/processTermWords";
import { orderedLabels, termName } from "../features/ontology";
import { formatCalendarDate } from "../shared/formatting/dateTimes";
import { segmentDisplayName } from "../shared/formatting/segmentNames";
import { readableTriple } from "../shared/formatting/triples";
import { parseNTriple } from "../shared/rdf/nTriples";
import { documentOfSegmentRef, formatDocumentVersionRef } from "../shared/references/contentReferences";
import { setStoredString, useStoredString } from "../shared/storage/storedString";
import AppButton from "../ui/buttons/AppButton";
import IconButton from "../ui/buttons/IconButton";
import Chip from "../ui/feedback/Chip";
import OptionLabel from "../ui/forms/OptionLabel";
import SegmentedControl from "../ui/navigation/SegmentedControl";
import { chipClassName } from "../ui/styles/chipStyles";
import { classNames } from "../ui/styles/classNames";
import { provideRegestHost } from "../vendor/regest-view";

provideRegestHost({
  AppButton,
  IconButton,
  Chip,
  OptionLabel,
  SegmentedControl,
  classNames,
  chipClassName,
  sentenceCase,
  orderedLabels,
  termName,
  segmentDisplayName: (segmentPath) => segmentDisplayName(segmentPath),
  formatCalendarDate,
  readableTriple,
  displayKeyOf,
  partitionDisplaySources,
  documentOfSegmentRef,
  formatDocumentVersionRef,
  parseNTriple,
  useStoredString,
  setStoredString,
});

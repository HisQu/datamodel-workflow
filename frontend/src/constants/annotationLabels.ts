/**
 * Note: This is only a temporary solution until we use the provided annotationlabels from github! Right now this only exists as a convenience for the frontend and for testing the annotation span inference.
 */

export interface AnnotationLabelOption {
  name: string;
  colorClass: string;
  barColorClass: string;
}

export const ANNOTATION_LABELS: AnnotationLabelOption[] = [
  {
    name: "Person",
    colorClass: "bg-sky-100 text-sky-900 ring-sky-300",
    barColorClass: "bg-sky-500",
  },
  {
    name: "Ort",
    colorClass: "bg-emerald-100 text-emerald-900 ring-emerald-300",
    barColorClass: "bg-emerald-500",
  },
  {
    name: "Datum",
    colorClass: "bg-amber-100 text-amber-900 ring-amber-300",
    barColorClass: "bg-amber-500",
  },
  {
    name: "Institution",
    colorClass: "bg-violet-100 text-violet-900 ring-violet-300",
    barColorClass: "bg-violet-500",
  },
  {
    name: "Amt",
    colorClass: "bg-rose-100 text-rose-900 ring-rose-300",
    barColorClass: "bg-rose-500",
  },
  {
    name: "KirchlichesAmt",
    colorClass: "bg-pink-100 text-pink-900 ring-pink-300",
    barColorClass: "bg-pink-500",
  },
  {
    name: "GeistlicherStand",
    colorClass: "bg-indigo-100 text-indigo-900 ring-indigo-300",
    barColorClass: "bg-indigo-500",
  },
  {
    name: "Diözese",
    colorClass: "bg-cyan-100 text-cyan-900 ring-cyan-300",
    barColorClass: "bg-cyan-500",
  },
  {
    name: "Patrozinium",
    colorClass: "bg-fuchsia-100 text-fuchsia-900 ring-fuchsia-300",
    barColorClass: "bg-fuchsia-500",
  },
  {
    name: "Pfründe",
    colorClass: "bg-teal-100 text-teal-900 ring-teal-300",
    barColorClass: "bg-teal-500",
  },
  {
    name: "Rechtsvorgang",
    colorClass: "bg-red-100 text-red-900 ring-red-300",
    barColorClass: "bg-red-500",
  },
  {
    name: "Quelle",
    colorClass: "bg-zinc-100 text-zinc-900 ring-zinc-300",
    barColorClass: "bg-zinc-500",
  },
  {
    name: "Ereignis",
    colorClass: "bg-lime-100 text-lime-900 ring-lime-300",
    barColorClass: "bg-lime-500",
  },
];

export const ANNOTATION_LABEL_NAMES = ANNOTATION_LABELS.map((label) => label.name);

export function getAnnotationLabelOption(labelName: string): AnnotationLabelOption | undefined {
  return ANNOTATION_LABELS.find((label) => label.name === labelName);
}

export function isKnownAnnotationLabel(labelName: string): boolean {
  return ANNOTATION_LABEL_NAMES.includes(labelName);
}

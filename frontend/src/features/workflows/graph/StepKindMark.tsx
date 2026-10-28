import { CpuChipIcon, UserIcon, WrenchScrewdriverIcon } from "@heroicons/react/16/solid";
import type { ComponentType, SVGProps } from "react";
import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import { stepKindText } from "../inputCards/typeWords";
import { stepKindOfDefinition, type StepDefinitionKind, type StepKind } from "./stepKind";

const ICONS: Readonly<Record<StepKind, ComponentType<SVGProps<SVGSVGElement>>>> = {
  person: UserIcon,
  agent: CpuChipIcon,
  tool: WrenchScrewdriverIcon,
};

/**
 * Whose step it is, at a glance (F61, F95): the kind's icon in its theme colour, and its word
 * from the process ontology (`stepKindText`). The same mark on the graph's cards, in the list
 * view and in a Thread's steps, so a person's steps read apart from an agent's and a tool's
 * without reading a prefix.
 */
export default function StepKindMark({ kind, className = "" }: { kind: StepDefinitionKind; className?: string }) {
  const { t } = useTranslation();
  const shown = stepKindOfDefinition(kind);
  if (shown === null) return null;
  const Icon = ICONS[shown];
  return (
    <span className={classNames("app-step-kind-mark inline-flex items-center gap-1 text-xs", `app-step-kind-${shown}`, className)}>
      <Icon className="app-step-kind-icon h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span className="truncate">{stepKindText(kind, t)}</span>
    </span>
  );
}

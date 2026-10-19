import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import { mentionText, type MentionCandidate } from "./mentions";

interface MentionSuggestionsProps {
  candidates: readonly MentionCandidate[];
  activeIndex: number;
  onChoose: (candidate: MentionCandidate) => void;
}

/** The list of mentions that match what is typed after `@`. */
export default function MentionSuggestions({ candidates, activeIndex, onChoose }: MentionSuggestionsProps) {
  const { t } = useTranslation();
  return (
    <ul role="listbox" aria-label={t("threads.composer.mentions")} className="app-dropdown-panel absolute bottom-full left-0 z-20 mb-1 max-h-48 w-64 overflow-y-auto p-1">
      {candidates.map((candidate, index) => (
        <li
          key={candidate.kind === "agent" ? "agent" : candidate.userId}
          role="option"
          aria-selected={index === activeIndex}
          className={classNames("app-nav-item cursor-pointer px-2 py-1 text-sm", index === activeIndex && "app-nav-item-active")}
          onMouseDown={(event) => {
            event.preventDefault();
            onChoose(candidate);
          }}
        >
          <span className="font-medium">{mentionText(candidate)}</span>
          <span className="app-text-muted ml-2 text-xs">
            {candidate.kind === "agent" ? t("threads.composer.agentCandidate") : t("threads.composer.memberCandidate")}
          </span>
        </li>
      ))}
    </ul>
  );
}

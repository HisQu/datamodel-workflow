import { WorkspaceLink } from "../../../shell/workspace";
import { Trans, useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import { agentLimitsText, limitsText, readName, sizeText } from "./contextText";
import type { ResourceAccess } from "./resourceAccess";
import { tokens, type AgentContext, type StepContext, type ToolContext } from "./stepContext";
import EmptyState from "../../../ui/feedback/EmptyState";
import { PortName, StepName } from "../model/StepPortName";
import { portHandle, portOfHandle } from "../model/graphPorts";
import type { StepGraphNode, WorkflowGraph } from "../model/workflowGraph";

interface StepContextDetailsProps {
  context: StepContext;
  node: StepGraphNode;
  graph: WorkflowGraph;
}

/** One step's reads, writes and agent context or tool limits, as the context panel shows them. */
export default function StepContextDetails({ context, node, graph }: StepContextDetailsProps) {
  const { t } = useTranslation();
  return (
    <div className="space-y-3 text-xs">
      {context.agent === null ? null : <AgentDetails agent={context.agent} />}
      {context.tool === null ? null : <ToolDetails tool={context.tool} />}
      <ReadList
        title={t("workflows.context.reads")}
        reads={context.reads.filter((read) => read.access !== "search")}
        node={node}
        graph={graph}
      />
      <ReadList
        title={t("workflows.context.writes")}
        reads={context.writes.filter((read) => read.access !== "search")}
        node={node}
        graph={graph}
      />
    </div>
  );
}

function ReadList({
  title,
  reads,
  node,
  graph,
}: { title: string; reads: readonly ResourceAccess[] } & Pick<StepContextDetailsProps, "node" | "graph">) {
  const { t } = useTranslation();
  return (
    <section className="space-y-1">
      <h4 className="app-title font-semibold">{title}</h4>
      {reads.length === 0 ? (
        <EmptyState>{t("workflows.context.nothing")}</EmptyState>
      ) : (
        <ul className="space-y-1">
          {reads.map((read, index) => (
            <ReadRow key={`${read.via}-${String(index)}`} read={read} node={node} graph={graph} />
          ))}
        </ul>
      )}
    </section>
  );
}

/** One read: its resource and access as chips, then what, through which input, limits and size. */
function ReadRow({ read, node, graph }: { read: ResourceAccess } & Pick<StepContextDetailsProps, "node" | "graph">) {
  const { t, i18n } = useTranslation();
  const limits = limitsText(read, t);
  const edge =
    read.access === "step_input"
      ? graph.edges.find(
          (candidate) => candidate.target === node.id && candidate.targetPort === portHandle.input(read.name),
        )
      : undefined;
  const producer = graph.nodes.find((candidate) => candidate.id === edge?.source);
  const part = portOfHandle(edge?.sourcePort, "out") ?? read.from?.part;
  const from =
    read.access !== "step_input" ? null : read.from === null ? (
      t("workflows.context.unbound")
    ) : (
      <Trans
        i18nKey="workflows.context.from"
        components={{
          step: <StepName node={producer} stepKey={read.from.fromStep} />,
          part: <PortName node={producer} name={part ?? read.from.part} direction="output" />,
        }}
      />
    );
  return (
    <li className="app-context-read flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
      <span
        className={`app-context-access app-context-access-${read.access}`}
        title={t(`workflows.context.accessHelp.${read.access}`)}
      >
        {t(`workflows.context.access.${read.access}`)}
      </span>
      <span className="app-text-muted">{t(`workflows.context.resources.${read.resource}`)}</span>
      {read.reference === null ? (
        <span className="app-title font-medium">
          {read.access === "step_input" ? (
            <PortName node={node} name={read.name} direction="input" />
          ) : (
            readName(read, t)
          )}
        </span>
      ) : (
        <WorkspaceLink route={appPaths.item(read.reference)} className="app-link font-medium underline">
          {readName(read, t)}
        </WorkspaceLink>
      )}
      <code className="app-text-muted">{`{${read.via}}`}</code>
      {from === null ? null : <span className="app-text-muted">{from}</span>}
      {limits === "" ? null : <span>{limits}</span>}
      {read.access === "step_input" || read.access === "session" ? null : (
        <span className="app-text-muted">({sizeText(read.size, t, i18n.resolvedLanguage)})</span>
      )}
    </li>
  );
}

function AgentDetails({ agent }: { agent: AgentContext }) {
  const { t } = useTranslation();
  const maximum = agent.compaction.maximumInputTokens;
  const compaction =
    agent.compaction.method === "none"
      ? t("workflows.context.compaction.none")
      : agent.compaction.method === "fit_to_budget" && maximum !== null
        ? t("workflows.context.compaction.fit_to_budget", { count: maximum })
        : t("workflows.context.compaction.other", {
            method: agent.compaction.method,
            version: agent.compaction.version,
          });
  return (
    <>
      <section className="space-y-1">
        <h4 className="app-title font-semibold">{t("workflows.context.knownTokens", { count: agent.knownTokens })}</h4>
        <p className="app-text-muted">
          {t("workflows.context.promptTokens", { count: agent.promptTokens })} {compaction}{" "}
          {t(`workflows.context.session.${agent.session}`)}
          {agent.contextTokens === null
            ? null
            : ` ${t("workflows.context.contextWindow", { count: agent.contextTokens })}`}
          {agent.limits === null ? null : ` ${agentLimitsText(agent.limits, t)}`}
        </p>
      </section>
      {agent.sections.length === 0 ? null : (
        <section className="space-y-1">
          <h4 className="app-title font-semibold">{t("workflows.context.sections")}</h4>
          <ol className="space-y-0.5">
            {agent.sections.map((section, index) => (
              <li key={`${section.heading ?? ""}-${String(index)}`} className="flex flex-wrap gap-x-1.5">
                <span className="app-title">{section.heading ?? t("workflows.context.untitledSection")}</span>
                {section.placeholders.map((name) => (
                  <PlaceholderChip key={name} name={name} agent={agent} />
                ))}
                <span className="app-text-muted">
                  {t("workflows.context.ownTokens", { count: tokens(section.characters) })}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
      <section className="space-y-1">
        <h4 className="app-title font-semibold">{t("workflows.context.tools")}</h4>
        <ul className="flex flex-wrap gap-1">
          {agent.tools.map((tool) => (
            <li key={tool.name} className="app-context-tool" title={t(`workflows.context.resources.${tool.resource}`)}>
              <code>{tool.name}</code>
              {tool.writes ? <span className="app-text-muted"> · {t("workflows.context.writesMarker")}</span> : null}
              {tool.grant === "skills" ? (
                <span className="app-text-muted"> · {t("workflows.context.grantedWithSkills")}</span>
              ) : null}
            </li>
          ))}
        </ul>
        {agent.skills === 0 ? null : (
          <p className="app-text-muted">{t("workflows.context.skills", { count: agent.skills })}</p>
        )}
      </section>
    </>
  );
}

/** A placeholder in a prompt section, with where compaction reduces it. */
function PlaceholderChip({ name, agent }: { name: string; agent: AgentContext }) {
  const { t } = useTranslation();
  const reducedAt = agent.placeholders.find((placeholder) => placeholder.name === name)?.reducedAt ?? null;
  return (
    <code className="app-context-placeholder">
      {`{${name}}`}
      {reducedAt === null ? null : (
        <span className="app-text-muted"> {t("workflows.context.reducedAt", { position: reducedAt })}</span>
      )}
    </code>
  );
}

function ToolDetails({ tool }: { tool: ToolContext }) {
  const { t } = useTranslation();
  const unknown = t("workflows.context.tool.unknownLimit");
  const limit = (value: number | null) => (value === null ? unknown : value);
  return (
    <section className="space-y-1">
      <p className="app-title">
        {tool.builtIn
          ? t("workflows.context.tool.builtIn", { tool: tool.tool })
          : t("workflows.context.tool.item", { tool: tool.tool, runtime: tool.runtime ?? unknown })}{" "}
        {t(`workflows.context.tool.model.${tool.modelUse ?? "unknown"}`, { model: tool.model ?? "" })}
      </p>
      {tool.builtIn ? null : (
        <p className="app-text-muted">
          {t("workflows.context.tool.limits", {
            seconds: limit(tool.limits.timeoutSeconds),
            memory: limit(tool.limits.memoryMegabytes),
            output: limit(tool.limits.outputMegabytes),
          })}
        </p>
      )}
    </section>
  );
}

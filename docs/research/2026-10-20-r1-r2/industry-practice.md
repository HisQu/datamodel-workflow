# Reusable Instructions für AI-Agenten: Packaging, Scope, Distribution, Versionierung, Evaluation und Retirement

**Stand:** 19. Oktober 2026, Europe/Berlin.  
**Untersuchungsgegenstand:** wiederverwendbare prozedurale Instruktionen für Coding- und Knowledge-Work-Agenten, insbesondere „skills“, „rules“, „custom instructions“, „memories“, „prompts“, „plugins“ und verwandte Artefakte.

**Quellenkennzeichnung in diesem Bericht:** **[Dokumentation]** = offizielle Herstellerdokumentation, Changelog, Hersteller-Repository oder offizieller Hersteller-Blog; **[Spezifikation]** = normative/offizielle Spezifikation; **[Preprint]** = noch nicht als peer-reviewed ausgewiesene Forschungsarbeit; **[Practitioner Report]** = Primärquelle aus einer Community-/Practitioner-Implementierung. Die Quellenkürzel **[S1]–[S45]** verweisen auf das vollständige Quellenverzeichnis am Ende. Bei Negativbefunden wie „nicht dokumentiert“ bedeutet die Quellenangabe: In den zitierten aktuellen Spezifikationen beziehungsweise Lifecycle-Dokumentationen ist dafür kein Mechanismus ausgewiesen; dies ist **kein Beweis**, dass intern oder in nichtöffentlichen Produkten kein solcher Mechanismus existiert.

## Ergebnis in Kürze und Methode

Die Praxis hat sich bis Oktober 2026 deutlich konsolidiert, aber **nicht auf einen einzigen Instruktionsmechanismus**. Stattdessen existieren drei Schichten nebeneinander:

Erstens gibt es **persistente Kontextdateien und Regeln** wie `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md`, Cursor Rules und JetBrains Project Rules. Diese sind typischerweise repository- oder benutzergebunden und werden ganz oder konditional in den Kontext aufgenommen. **[Dokumentation; S11, S15, S23, S24, S32, S36, S37]** citeturn3view1turn22view6turn9view3turn22view5turn12view2

Zweitens gibt es **progressiv offengelegte Skills**: kleine Pakete mit `SKILL.md`, deren Name und Beschreibung zuerst sichtbar sind und deren eigentliche Instruktionen und Ressourcen erst bei Relevanz geladen werden. Das offene Agent-Skills-Format ist inzwischen die gemeinsame Basis unter anderem bei Anthropic, OpenAI/Codex, Cursor, GitHub Copilot und Gemini CLI; das Format standardisiert aber **weder Organisations-Scope noch Marketplace, Publisher-Identität, Modellbindung, Evaluation oder Retirement**. **[Spezifikation; S5] [Dokumentation; S1, S10, S16, S21, S30]** citeturn22view3turn14search12turn3view0turn15search11turn14search1turn23view7

Drittens gibt es **Distribution-/Packaging-Schichten**: Claude Plugins, Cursor Plugins, GitHub/Copilot Plugins, Gemini Extensions sowie seit August 2026 die offene **Agent Plugins Specification 1.0**, die Agent Skills und MCP-Server in einem transportablen Paket zusammenfasst. Diese Schicht ist bewusst von der Skill-Semantik getrennt. **[Spezifikation; S29] [Dokumentation; S2, S17, S28, S33]** citeturn20view2turn22view8turn15search6turn13search15turn14search2

Der stärkste gemeinsame Trend ist damit **„metadata first, instructions on demand, resources last“**. Das spart Kontext, erzeugt aber ein neues Selektionsproblem: Schon die Skill-Beschreibung wird zu einem Retrieval-/Routing-Modell, dessen Fehltrigger und Nichttrigger separat evaluiert werden müssen. Anthropic und OpenAI dokumentieren dafür inzwischen explizite Skill-Eval-Workflows. **[Spezifikation; S5] [Dokumentation; S3, S13]** citeturn22view3turn23view12turn23view13turn22view1

Der zweite große Trend ist **Scope als Deployment-Achse**: persönliche Instruktion → Projekt/Repository → Team/Organisation → öffentlicher Marketplace. Der Übergang erfolgt meist nicht durch eine abstrakte ACL im Skill selbst, sondern durch **Kopieren, Git-Commit, Installation in ein anderes Verzeichnis oder Publizieren in einen Marketplace**. Cursor ist hier besonders explizit: persönliche Skills können privat zu Cloud Agents synchronisiert oder separat in einen Team-Marketplace publiziert werden; GitHub und Gemini haben ebenfalls getrennte Personal-/Repository- beziehungsweise User-/Workspace-Verzeichnisse. **[Dokumentation; S16, S22, S30, S31]** citeturn15search11turn22view9turn14search17turn14search29

Der dritte Trend ist **Experience → instruction**. Im Jahr 2026 wird dies nicht mehr nur als manuelles Prompt Engineering behandelt. Gemini CLI Auto Memory extrahiert im Hintergrund Skill- und Memory-Änderungsvorschläge aus vergangenen Sitzungen, hält jedoch jede Änderung in einer Review-Inbox zurück; GitHub Copilot CLI analysiert mit `/chronicle improve` Reibungssignale in Session-Historien und lässt den Nutzer vorgeschlagene Änderungen an `.github/copilot-instructions.md` auswählen. Cursor Automations besitzen wiederum persistente Memory-Dateien zwischen Runs. **[Dokumentation; S18, S26, S34]** citeturn15search1turn18view0turn15search0

Der am wenigsten standardisierte Teil ist **Retirement**. OpenAI dokumentiert ausdrücklich, dass Instruktionen, die bei älteren Modellen hilfreich waren, GPT‑6 Astra übersteuern oder unnötige Arbeit erzeugen können; Anthropic hat mit `prompt-audit` ebenfalls Prüfungen auf veraltete beziehungsweise ältere Modellgenerationen adressierende Instruktionen. Die offenen Skill- und Plugin-Spezifikationen tragen dagegen kein normatives `target-model`, `introduced-for-model`, `expires`, `superseded-by` oder vergleichbares Retirement-Metadatum. **[Dokumentation; S1, S14] [Spezifikation; S5, S29]** citeturn23view3turn22view2turn22view3turn20view2

Methodisch wurden primär Herstellerdokumentation, Spezifikationen, offizielle Repositories, Changelogs sowie Forschungs-Preprints herangezogen. Community-Repositories wie pstack und Superpowers werden als **Practitioner Reports**, nicht als unabhängige Wirksamkeitsnachweise behandelt. Die Forschung zu Skill-Injection und prompt-/modellübergreifender Instabilität wird ebenfalls nicht mit Vendor-Dokumentation gleichgesetzt. **[Practitioner Report; S39, S40] [Preprint; S41–S44]** citeturn20view0turn20view1turn21search20turn21academia40turn21search5turn21search1

## Vergleichsmatrix

| Plattform / Standard | Mechanismen | Scope | Aktivierung | Sharing / Versionierung / laufende Sessions | Erstellung aus Erfahrung | Evaluation | Retirement / Modellwechsel |
|---|---|---|---|---|---|---|---|
| **Anthropic / Claude Code** | `SKILL.md`-Skills, `CLAUDE.md`, Plugins als Bundle für Skills/Hooks/Subagents/MCP; Skill Creator. **[Dokumentation; S1–S4]** citeturn14search24turn22view0 | Skills können projektbezogen, benutzerbezogen oder pluginbereitgestellt sein; eigene Marketplace-Repositories ermöglichen Team-/Org-Verteilung. **[Dokumentation; S1,S2]** citeturn14search12turn14search0 | Automatisch anhand Description oder explizit `/skill`; progressive Disclosure. `allowed-tools` kann während des Skill-Turns Berechtigungen vorab gewähren. **[Dokumentation; S1]** citeturn23view2 | Plugins aus Git/Marketplace, Updates über Marketplace-Mechanismus. Geänderte erneut aufgerufene Skill-Inhalte werden erneut in die Conversation aufgenommen; Skill-Kontext kann Compaction überleben. Skill-Format selbst besitzt keine normative Skill-Version. **[Dokumentation; S1,S2] [Spezifikation; S5]** citeturn14search6turn22view8turn22view3 | Skill Creator erzeugt/ändert Skills iterativ, einschließlich Evals, Human Review und Packaging; keine dokumentierte allgemeine automatische Transcript→Skill-Promotion wie bei Gemini Auto Memory. **[Dokumentation; S3]** citeturn23view12turn23view13 | With-skill/without-skill beziehungsweise old/new baseline; assertions, Pass Rate, Tokens, Laufzeit, qualitative Human Review, optional blinder Vergleich. **[Dokumentation; S3,S45]** citeturn23view12turn23view13turn0search31 | `/doctor prompt-audit` und `/claude-api prompt-audit` adressieren veraltete, widersprüchliche und für ältere Modelle geschriebene Instruktionen. **[Dokumentation; S1]** citeturn23view3 |
| **OpenAI / Codex** | Agent Skills, Plugins, globales und repository-hierarchisches `AGENTS.md`; API-hosted Skills als versionierte Bundles. **[Dokumentation; S10–S12]** citeturn3view0turn4view2turn3view3 | Repo-Skills `.codex/skills`, User-Skills `~/.codex/skills`; `AGENTS.md` global plus hierarchisch im Repository. **[Dokumentation; S11,S13]** citeturn4view2turn22view1 | Skills explizit über Skill-UI/`$` oder implizit nach Description; progressive Disclosure. `AGENTS.md` gehört zum immer geladenen Instruction Chain. **[Dokumentation; S10,S11]** citeturn3view0turn4view3 | Git/Plugins für lokale Skills; API-Skills als versionierte Bundles, wobei eine konkrete Version referenziert werden kann. `AGENTS.md`-Instruction-Chain wird beim Run aufgebaut, nicht fortlaufend neu konstruiert. **[Dokumentation; S11,S12]** citeturn4view0turn4view2 | Built-in Skill Creator; allgemeine Trace→Eval→Harness-Verbesserung wird dokumentiert, aber keine allgemeine automatische Chat-Memory-Promotion zu Skills wie bei Gemini. **[Dokumentation; S13]** citeturn22view1 | OpenAI dokumentiert getrennt Triggering und Task-Verhalten und empfiehlt reproduzierbare Codex-Traces plus deterministische Checks. **[Dokumentation; S13]** citeturn23view0turn22view1 | Explizit: GPT‑6 Astra macht Teile älterer „handholding“-Instruktionen überflüssig oder kontraproduktiv; `AGENTS.md` und Skills sollen nach Modellwechseln überprüft werden. **[Dokumentation; S14]** citeturn22view2 |
| **Cursor** | Project/User/Team Rules, `AGENTS.md`, Agent Skills, Cursor-/Agent-Plugins, Automations Memories; historisch Editor Memories. **[Dokumentation; S15–S20]** citeturn22view6turn15search11turn15search6turn15search1 | Project, User, Team und Workspace; persönliche Skills können privat zu Cloud Agents synchronisiert oder in den Team-Marketplace publiziert werden. **[Dokumentation; S15–S18]** citeturn15search10turn15search11turn15search2 | Rules: always, Glob-/Dateimuster, manuell oder intelligent/model-decided; Skills: model-decided oder explizit, inklusive `disable-model-invocation`. Team Rules mit Pattern werden erst relevant, wenn passende Dateien gelesen werden. **[Dokumentation; S15,S16,S46]** citeturn15search11turn15search8 | Project Rules über Git; öffentliche Plugins werden von Cursor manuell geprüft; Team Marketplaces haben Gruppen-ACLs und Default Off/On/Required. Keine veröffentlichte generelle Session-Snapshot-Semantik für Rule-Änderungen gefunden. **[Dokumentation; S17]** citeturn15search2 | Historische Memories wurden aus Gesprächen generiert und erhielten 2025 einen Approval-Schritt; 2026 speichern Automations Memory-Dateien über Runs und können sie selbst löschen/aktualisieren. `/migrate-to-skills` generiert Skills aus geeigneten Rules/Commands. **[Dokumentation; S16,S18–S20]** citeturn7view3turn7view4turn15search1turn15search11 | Keine dokumentierte Cursor-spezifische Skill-A/B-Eval-Suite analog Anthropic/OpenAI in den untersuchten öffentlichen Docs; Marketplace-Popularität misst Nutzung, nicht Effekt. **[Dokumentation; S16,S17]** citeturn7view2turn15search11 | Disable/Delete/Migration sind dokumentiert; kein dokumentierter Modellgeneration-spezifischer Audit/Expiry-Mechanismus gefunden. **[Dokumentation; S16,S18]** citeturn15search11turn15search1 |
| **GitHub Copilot** | Custom Instructions, path-specific instructions, `AGENTS.md`, Agent Skills, Plugins; CLI-Session-Analyse über Chronicle. **[Dokumentation; S21–S27]** citeturn14search1turn9view3turn17view0 | Personal, Repository sowie Organization/Enterprise auf unterstützten Oberflächen; Skills lokal persönlich oder repositorybezogen. **[Dokumentation; S21–S24]** citeturn22view9turn9view3 | Repo-Anweisungen automatisch; `applyTo`-Globs für path-specific instructions; Skills JIT nach Description oder manuell. CLI lädt Instructions bei Sessionstart. **[Dokumentation; S23–S25]** citeturn9view4turn9view5 | Git + `gh skill search/preview/install/update/publish`; GitHub warnt ausdrücklich, dass solche Skills nicht verifiziert sind. CLI bietet `/skills reload`; damit gibt es einen expliziten Reload-Pfad innerhalb einer Session. **[Dokumentation; S22,S27]** citeturn22view9turn17view0 | `/chronicle improve` untersucht Session-Historie nach Korrekturen, wiederholten Fehlern und anderen Friktionssignalen, schlägt Änderungen vor und lässt Nutzer auswählen; aktuelle CLI referenziert zusätzlich `chronicle skills create/review/status` für Skill-Proposals aus beobachteter Nutzung. **[Dokumentation; S26,S27]** citeturn18view0turn17view0 | Keine veröffentlichte skill-spezifische kontrollierte Benchmark-Suite in den hier geprüften Copilot-Dokumenten; Chronicle liefert nutzungsbasierte Diagnose statt kausaler A/B-Evaluation. **[Dokumentation; S26]** citeturn18view0 | Remove/disable/update sind vorhanden; ein Modellgeneration-spezifisches Retirement-Feld beziehungsweise Prompt-Audit analog OpenAI/Anthropic ist nicht dokumentiert. **[Dokumentation; S22,S27]** citeturn22view9turn17view0 |
| **Google Gemini CLI** | `GEMINI.md`, Agent Skills, Extensions, Auto Memory. Die aktuelle Skills-Dokumentation weist darauf hin, dass Gemini CLI im Consumer-Pfad am 18.06.2026 durch Antigravity CLI ersetzt wurde. **[Dokumentation; S30–S34]** citeturn14search17turn22view5 | Built-in, Extension, User (`~/.gemini/skills`/`~/.agents/skills`) und Workspace (`.gemini/skills`/`.agents/skills`); `GEMINI.md` global und workspacebezogen. **[Dokumentation; S30,S32]** citeturn14search17turn14search26 | Skill-Metadaten beim Sessionstart; Modell ruft `activate_skill`; **jede Aktivierung** erfordert Zustimmung. `GEMINI.md` ist persistenter Kontext. **[Dokumentation; S30,S31,S32]** citeturn14search17turn10search26 | Skills per Remote-Repo oder `.skill`, Scope User/Workspace. Extensions werden bei Installation kopiert und ändern sich erst nach explizitem `gemini extensions update`. **[Dokumentation; S31,S33]** citeturn14search29turn14search2 | Auto Memory extrahiert Skills, Skill-Updates und Memory-Patches aus vergangenen Sessions; alles bleibt in einer Inbox, bis der Nutzer liest und genehmigt. Skill-Promotion wird erst in der nächsten Session entdeckt; genehmigte Memory-Patches werden im laufenden Kontext neu geladen. **[Dokumentation; S34]** citeturn15search0 | Gemini CLI besitzt allgemeine Behavioral-Evaluation-Infrastruktur in den Entwicklerdocs; eine veröffentlichte, skillspezifische Trigger-/Task-Effect-Methodik von der Detailtiefe der Anthropic/OpenAI Skill Creator wurde in den untersuchten öffentlichen Seiten nicht gefunden. **[Dokumentation; S30,S34]** citeturn23view7turn23view8 | Update/Disable/Inbox-Korrekturen sind möglich; keine standardisierte Modellgeneration-/Expiry-Metadaten im Skill-Format. **[Dokumentation; S34] [Spezifikation; S5]** citeturn15search0turn22view3 |
| **JetBrains AI Assistant / Agents** | Project Rules unter `.aiassistant/rules`, Agent-Instructions wie `AGENTS.md`/`CLAUDE.md`, Skill Manager; Skills aktuell insbesondere für Claude Agent und Codex. **[Dokumentation; S35–S38]** citeturn23view5turn12view2turn12view1 | IDE/global, Project und agent-spezifische Installationsziele; Projektdateien können mit dem Repository geteilt werden. **[Dokumentation; S35–S37]** citeturn23view5turn12view1 | Project Rules: Always, Manually, „By model decision“, File Patterns oder Off; Agent-Instructions werden von kompatiblen Agents automatisch gelesen. **[Dokumentation; S36,S37]** citeturn12view2turn12view1 | Skills können aus externen GitHub-Registries installiert werden; JetBrains beschreibt zusätzlich ein kuratiertes Repository mit Sicherheits-Screening. Kein allgemeiner Skill-Signatur-/Pinning-Standard dokumentiert. **[Dokumentation; S35,S38]** citeturn12view0turn12view3 | Kein dokumentierter automatischer Transcript→Skill- oder Memory-Promotion-Workflow in den untersuchten AI-Assistant-Seiten. **[Dokumentation; S35–S37]** citeturn23view5turn12view2 | Kein herstellerspezifisches Skill-Eval-Harness öffentlich dokumentiert gefunden. **[Dokumentation; S35,S36]** citeturn23view5turn12view2 | Disable/Uninstall vorhanden; kein dokumentiertes modellgeneration-spezifisches Retirement. **[Dokumentation; S35]** citeturn23view5 |
| **Open Agent Skills** | Ordner mit `SKILL.md`, YAML-Metadaten und optional `scripts/`, `references/`, `assets/`. **[Spezifikation; S5]** citeturn22view3 | Scope ist **nicht Teil der Spezifikation**; der Host entscheidet über User/Project/Team/Remote. **[Spezifikation; S5]** citeturn22view3 | Progressive Disclosure: Name+Description beim Discovery, Body beim Trigger, Ressourcen on demand. Experimentelles `allowed-tools`. **[Spezifikation; S5]** citeturn22view3 | Kein normatives Marketplace-, Publisher-Signatur-, Session- oder Skill-Versionsprotokoll; Versionierung liegt beim Host/Repository/Packaging-Layer. **[Spezifikation; S5]** citeturn22view3 | Nicht spezifiziert. **[Spezifikation; S5]** citeturn22view3 | Nicht spezifiziert. **[Spezifikation; S5]** citeturn22view3 | Kein Modelltarget/Expiry/Retirement-Feld spezifiziert. **[Spezifikation; S5]** citeturn22view3 |
| **MCP, einschließlich Skills Extension** | Base MCP hat Prompts, Resources und Tools; Skills Extension transportiert Agent Skills über Resources mit `skills/list`, `skills/get` und optionalem Directory Read. **[Spezifikation; S6–S8]** citeturn1search5turn23view4turn22view4 | MCP definiert Server-/Client-Protokoll, nicht persönliche versus organisationale Skill-Scope-Hierarchie. **[Spezifikation; S6,S8]** citeturn22view4 | Prompts sind user-controlled; Tools model-controlled. Skills werden lazy geladen und die Skills Extension sieht User Approval vor dem Acting-on-Skill vor. **[Spezifikation; S7,S8]** citeturn23view4turn23view15 | Dateien tragen Größe und Digest; Approval ist an den genehmigten `{URI,digest}`-Satz gebunden. Ändert sich der Resource-Satz, wird die vorherige Freigabe widerrufen und neue Zustimmung verlangt. **[Spezifikation; S8]** citeturn23view15 | Nicht Teil des Protocols. **[Spezifikation; S6,S8]** citeturn22view4 | Conformance/Integrity, nicht Task-Effektivität, ist spezifiziert. **[Spezifikation; S8]** citeturn23view15 | Protocol-/Extension-Kompatibilität ist geregelt; modellbezogenes Instruction Retirement nicht. **[Spezifikation; S8]** citeturn22view4 |
| **Agent Plugins 1.0** | Vendor-neutrales Paket `plugin.json` + Agent Skills + `mcp.json`; client-spezifische Erweiterungen über Namespaces. **[Spezifikation; S29]** citeturn20view2 | Scope/Marketplace bleibt Client-Sache. **[Spezifikation; S29]** citeturn20view2 | Skill-Aktivierung wird nicht neu definiert, sondern an Agent Skills/Client delegiert. **[Spezifikation; S29]** citeturn20view2 | Verpflichtender `$schema`-Versionsbezug; optionales Plugin-`version`; unbekannte/unsupported Spec-Version muss abgelehnt werden. Die Spezifikation definiert keine Publisher-Signatur. **[Spezifikation; S29]** citeturn20view2turn23view16 | Nicht spezifiziert. **[Spezifikation; S29]** citeturn20view2 | Validierung/Conformance, nicht Aufgabenwirkung. **[Spezifikation; S29]** citeturn20view2 | Spec-Versionierung ja; Modellgeneration-Retirement nein. **[Spezifikation; S29]** citeturn20view2 |
| **pstack** | Große Community-Sammlung normaler Agent Skills plus Cursor-Plugin und Multi-Agent-/Multi-Model-Workflows. **[Practitioner Report; S39]** citeturn20view0 | Kann über Skills-CLI selektiv in Claude, Codex, Cursor, Pi u.a. installiert werden; Ursprung ist Cursor, Standalone-Mirror existiert. **[Practitioner Report; S39]** citeturn20view0 | Skills automatisch/explicit je Harness; `poteto-mode` orchestriert weitere Workflows. Setup kann Modelle/Rollen explizit konfigurieren – eine Community-Lösung für Modellkonditionierung, nicht Teil des Agent-Skills-Standards. **[Practitioner Report; S39]** citeturn13search16turn20view0 | Git-Repository, Cursor-/Claude-Pluginwege und generierte Harness-Bäume; Änderungen per Git/PR. **[Practitioner Report; S39]** citeturn20view0 | Enthält Reflect-/Teach-/Verification-artige Skills, aber keine herstellerseitige automatische Memory-Promotion. **[Practitioner Report; S39]** citeturn20view0 | Enthält eigene Verifikations-/Benchmark-Praktiken; kein veröffentlichter kontrollierter plattformübergreifender Wirksamkeitsnachweis im Repository. **[Practitioner Report; S39]** citeturn20view0 | Keine formale Modell-Retirement-Metadaten; Modellkonfiguration wird praxisbezogen aktualisiert. **[Practitioner Report; S39]** citeturn20view0 |
| **obra/superpowers** | Softwareentwicklungs-Methodik aus komponierbaren Skills plus initialen Instruktionen; Adapter/Packages für zahlreiche Harnesses. **[Practitioner Report; S40]** citeturn20view1 | Je Harness separat installierbar; öffentliche Marketplace-/Repo-Distribution. **[Practitioner Report; S40]** citeturn20view1 | Kernidee ist automatische Skill-Aktivierung; bestimmte Harnesses benötigen Start-/Adapterinstruktionen. **[Practitioner Report; S40]** citeturn20view1 | Git-Versionierung und Marketplace-/Extension-Updates pro Harness; Repository verlangt PRs und plattformübergreifende Kompatibilität für Skill-Änderungen. **[Practitioner Report; S40]** citeturn20view1 | Skills selbst lehren Workflows; kein automatisches Transcript→Skill-Memory-System dokumentiert. **[Practitioner Report; S40]** citeturn13search29turn20view1 | Repository enthält Tests und einen `writing-skills`-Workflow, aber keine unabhängige veröffentlichte Effektstudie. **[Practitioner Report; S40]** citeturn20view1 | Updates sind harnessbezogen; kein standardisiertes modellgeneration-spezifisches Retirement. **[Practitioner Report; S40]** citeturn20view1 |

## Mechanismen, Scope und Aktivierung

**Frage zu den Mechanismen.** Der wichtigste Unterschied verläuft inzwischen nicht mehr entlang von Herstellern, sondern entlang der **Lebensdauer und Ladeweise einer Instruktion**. Persistente Projektinstruktionen (`AGENTS.md`, `GEMINI.md`, Copilot instructions, Rules) sind Policy-artig: Sie sagen dem Agenten, *wie er im Allgemeinen in diesem Kontext arbeiten soll*. Skills sind capability-artig: Sie sagen, *wie eine bestimmte wiederkehrende Aufgabe ausgeführt werden soll*, und werden erst bei Relevanz vollständig geladen. Plugins/Extensions wiederum sind Distributionseinheiten, die mehrere solcher Komponenten zusammenfassen. **[Dokumentation; S1,S10,S11,S15–S17,S21–S24,S30–S33] [Spezifikation; S5,S29]** citeturn14search24turn15search10turn14search16turn20view2

Anthropic hat diese Trennung besonders deutlich gemacht: `CLAUDE.md`-artige Information ist persistenter Kontext, während Skill-Inhalte grundsätzlich erst beim Gebrauch geladen werden; Plugins bilden die Packaging-Schicht für Skills, Hooks, Subagents und MCP. **[Dokumentation; S1,S2]** citeturn14search24turn14search12 OpenAI verwendet dasselbe Grundmuster mit Skills einerseits und dem hierarchisch zusammengesetzten `AGENTS.md`-Instruction-Chain andererseits. **[Dokumentation; S10,S11]** citeturn3view0turn4view2 Cursor hält sowohl seine ältere Rules-Abstraktion als auch Agent Skills aufrecht; dynamische „Apply Intelligently“-Rules können inzwischen mit `/migrate-to-skills` in Skills überführt werden, während Always- oder Glob-Rules bewusst Rules bleiben. **[Dokumentation; S15,S16]** citeturn15search11

GitHub Copilot hält ebenfalls mehrere semantisch verschiedene Formen nebeneinander: Custom Instructions für allgemeines Verhalten, path-specific Instructions für dateibezogene Policies, `AGENTS.md` für portierbare Repository-Instruktionen und Agent Skills für JIT-Fähigkeiten. **[Dokumentation; S21–S24]** citeturn9view3turn9view4 JetBrains geht noch einen Schritt in Richtung Meta-Host: Das IDE kann Project Rules verwalten und zugleich die nativen Skill-Verzeichnisse von Claude und Codex adressieren. **[Dokumentation; S35–S37]** citeturn23view5turn12view2

MCP sollte dabei **nicht mit Skills gleichgesetzt werden**. Im Base Protocol sind Prompts, Resources und Tools unterschiedliche Primitive; die 2026 finalisierte Skills Extension benutzt Resources als Transport für komplette Agent-Skill-Verzeichnisse. Sie definiert `skills/list` und `skills/get`, lässt aber die Skill-Semantik beim Agent-Skills-Standard. **[Spezifikation; S6–S8]** citeturn22view4turn23view4

Agent Plugins 1.0 löst wiederum ein anderes Problem: nicht *was ein Skill bedeutet*, sondern *wie Skills und MCP-Konfigurationen gemeinsam als portables Plugin verpackt werden*. Der Standard verlangt `plugin.json`, standardisiert Skill- und MCP-Locations und reserviert Reverse-Domain-Namespaces für clientspezifische Komponenten. **[Spezifikation; S29]** citeturn20view2 GitHub führte Support im August 2026 in VS Code, Copilot CLI und Copilot App ein; Cursor kann sowohl Agent Plugins als auch sein reichhaltigeres natives Cursor-Pluginformat laden. **[Dokumentation; S17,S28]** citeturn13search15turn15search6

**Frage zum Scope.** Es gibt de facto vier wiederkehrende Scope-Ebenen, aber **keine gemeinsame Scope-Semantik im Agent-Skills-Format**. Persönliche Instruktionen leben meist im Home-Verzeichnis oder in User Settings; Projektinstruktionen im Repository; Team-/Org-Instruktionen in einem zentralen Dashboard oder privaten Marketplace; öffentliche Instruktionen werden über GitHub beziehungsweise öffentliche Marketplaces verteilt. **[Spezifikation; S5] [Dokumentation; S2,S15–S17,S21–S24,S30–S37]** citeturn22view3turn15search2turn22view9turn14search17turn23view5

Ein Scope-Wechsel ist in den meisten Produkten deshalb **Deployment**, nicht Mutation eines `scope:`-Feldes. Bei GitHub wird ein Skill beispielsweise von `~/.copilot/skills` nach `.github/skills` beziehungsweise `.agents/skills` gebracht; bei Gemini wählt `skills install --scope workspace` statt User-Scope; bei Cursor kann ein persönlicher Skill entweder privat in Cloud Agents synchronisiert oder separat in einem Team Marketplace veröffentlicht werden. **[Dokumentation; S16,S22,S30,S31]** citeturn15search11turn22view9turn14search29

Dieser Unterschied ist governance-relevant: **Synchronisieren ist nicht Publizieren.** Cursor dokumentiert ausdrücklich, dass synchronisierte persönliche Skills privat bleiben, während Publishing eine Team-Kopie in einem vom Team gehosteten Repository erzeugt. Team-Admins können Marketplace-Zugriff nach Organisationsgruppen begrenzen und Installationsmodi auf Default Off, Default On oder Required setzen. **[Dokumentation; S16,S17]** citeturn15search11turn15search2

GitHub hat eine andere Governance-Topologie: persönliche, Repository- und organisationsweite Custom Instructions koexistieren, wobei Oberflächen unterschiedliche Precedence-Regeln anwenden. Auf GitHub.com ist eine Prioritätsordnung dokumentiert; andere Clients können Instruktionen stattdessen kombinieren. Damit ist selbst **Konfliktauflösung nicht vollständig plattformübergreifend portabel**. **[Dokumentation; S23]** citeturn9view3

**Frage zur Aktivierung.** Vier Aktivierungstypen haben sich herausgebildet:

**Always-on** findet man bei Repository-/Projektinstruktionen und nicht konditionalen Rules. **[Dokumentation; S11,S15,S24,S32,S36]** citeturn4view2turn22view6turn9view4turn22view5turn12view2

**File-conditioned** findet man bei Cursor Team/Project Rules, GitHub `.instructions.md` mit `applyTo` und JetBrains Project Rules mit File Patterns. Cursor änderte 2026 das Verhalten von Team Rules mit Pattern ausdrücklich so, dass eine `*.py`-Rule nicht mehr in jede Conversation geladen wird, sondern erst beim Lesen beziehungsweise Kontextualisieren einer passenden Datei. **[Dokumentation; S23,S36,S46]** citeturn15search8turn12view2

**Model-selected/JIT** ist das Agent-Skills-Muster: nur Metadaten sind zunächst sichtbar, der Body folgt nach Auswahl. Agent Skills empfiehlt etwa 100 Tokens für Metadaten, unter 5.000 Tokens für den aktivierten Instruction Body und ausgelagerte Ressourcen nach Bedarf. **[Spezifikation; S5]** citeturn22view3

**Explicit invocation/consent** reicht von `/skill`, `$skill` oder ähnlichen Befehlen bis zu echten Sicherheitsgates. Gemini verlangt eine Aktivierungsbestätigung für jeden Skill; die MCP Skills Extension spezifiziert Approval, das an die konkrete Skill-Ressourcenmenge gebunden wird. **[Dokumentation; S1,S10,S30,S31] [Spezifikation; S8]** citeturn23view2turn14search17turn10search26turn23view15

Eine **standardisierte Konditionierung auf Modell oder Modellversion existiert im Agent-Skills-Format nicht**. Die derzeitige Spezifikation besitzt dafür kein normatives Feld. **[Spezifikation; S5]** citeturn22view3 Modelle können allerdings außerhalb des Skills gewählt werden, und Community-Systeme können eigene Routing-Policies bauen: pstack konfiguriert beispielsweise Modelle pro Rolle/Workflow und schreibt diese Auswahl in harnessspezifische Rules. Das ist eine Practitioner-Konvention, keine portable Skill-Eigenschaft. **[Practitioner Report; S39]** citeturn13search16turn13search24 OpenAI warnt gerade deshalb, dass Repository-Skills von Agents mit unterschiedlichen Modellen benutzt werden können und eine Instruktion, die einem Modell hilft, ein anderes übersteuern kann. **[Dokumentation; S14]** citeturn22view2

## Teilen, Versionieren und Lernen aus Erfahrung

**Frage zu Sharing und Versionierung.** Die Ökosysteme unterscheiden heute mindestens drei verschiedene Arten von „Version“: **Repository-Version**, **Paketversion** und **In-Session-Snapshot**. Diese sollten nicht verwechselt werden. **[Dokumentation+Spezifikation; S2,S11,S12,S22,S29,S33]** citeturn22view8turn4view2turn4view0turn22view9turn20view2turn14search2

Bei repositorygebundenen Rules, `AGENTS.md`, `GEMINI.md` und Skills ist Git die häufigste reale Versionierungsinstanz. Der Skill-Standard selbst verlangt kein Skill-`version`-Feld. **[Spezifikation; S5] [Dokumentation; S11,S15,S21,S32]** citeturn22view3turn22view6turn14search1 Dagegen hat Agent Plugins 1.0 eine normativ identifizierte `$schema`-Version und optional eine Plugin-Version; ein Client muss eine nicht unterstützte Schema-Version ablehnen. **[Spezifikation; S29]** citeturn20view2 OpenAIs API-Skills gehen noch weiter und behandeln hochgeladene Skill-Bundles als versionierte Serverobjekte, die auch unter Angabe einer konkreten Version referenziert werden können. **[Dokumentation; S12]** citeturn4view0turn4view1

Bei Gemini Extensions ist die Installationssemantik bemerkenswert konservativ: Die CLI **kopiert** die Extension beim Installieren; Upstream-Änderungen kommen erst nach `gemini extensions update`. Dadurch ändert ein Git-Update nicht heimlich die lokale Installation. **[Dokumentation; S33]** citeturn14search2 Claude Marketplaces sind dagegen als kontrollierte Kataloge gedacht, aus denen Teams Updates beziehen können; `claude plugin update` beziehungsweise Marketplace-Refresh bilden die explizite Update-Grenze. **[Dokumentation; S2]** citeturn14search0turn14search6

Der interessanteste Standard für **Integrität während einer laufenden Nutzung** ist gegenwärtig die MCP Skills Extension. Jeder statische Skill-Resource-Eintrag führt Größe und SHA‑256-Digest. Ein Host prüft Größe, Digest und Frontmatter. Wenn ein Server nach erteilter Zustimmung Dateien hinzufügt oder den Ressourcen-Satz verändert, gilt die bestehende Approval-Bindung nicht mehr; der Host muss den Skill als verändert behandeln und neue Zustimmung einholen. **[Spezifikation; S8]** citeturn23view15 Das ist mehr als bloße Cache-Invalidierung, aber weniger als eine Publisher-Signatur: Ein Digest beweist Inhaltsidentität, nicht die Identität des Herausgebers. **[Spezifikation; S8]** citeturn23view15

**Publisher-Signaturen sind eine auffällige Lücke.** Weder der aktuelle Agent-Skills-Standard noch Agent Plugins 1.0 spezifizieren in den untersuchten normativen Feldern eine paketweite kryptographische Publisher-Signatur. GitHub sagt deshalb explizit, dass über `gh skill` gefundene Skills **nicht von GitHub verifiziert** werden und vor der Installation mit `gh skill preview` inspiziert werden sollen. **[Spezifikation; S5,S29] [Dokumentation; S22]** citeturn22view3turn23view16turn22view9

Vendor-Marketplaces kompensieren diese Lücke teilweise mit Prozesskontrollen. Cursor sagt, dass Plugins vor Aufnahme in den offiziellen Marketplace manuell geprüft werden; Team Marketplaces können Admin-Governance erzwingen. **[Dokumentation; S17]** citeturn15search2 JetBrains beschreibt sein eigenes Skill Repository als gefiltert und unter anderem auf Prompt Injection, Data Exfiltration und schädlichen Code geprüft. **[Dokumentation; S38]** citeturn12view3 Diese Kontrollen sind jedoch Marketplace-Policies, nicht portable Eigenschaften des Skill-Pakets.

Für **laufende Sessions** gibt es keine einheitliche Semantik:

OpenAI baut die `AGENTS.md`-Instruction-Chain beim Start eines Runs beziehungsweise einer Session auf; spätere Dateiedits sind daher nicht als kontinuierlicher Live-Refresh dokumentiert. **[Dokumentation; S11]** citeturn4view2turn4view3

GitHub Copilot CLI lädt Custom Instructions bei Sessionstart, hat aber mit `/skills reload` einen expliziten Skill-Reload-Befehl. **[Dokumentation; S25,S27]** citeturn9view5turn17view0

Gemini Auto Memory macht einen feinen Unterschied: genehmigte Memory-Patches werden für die aktuelle Session neu geladen, neu „promotete“ Skills werden dagegen ab der nächsten Session über normale Discovery gefunden. **[Dokumentation; S34]** citeturn15search0

Claude Code hält bereits aufgerufene Skill-Inhalte in der Conversation. Ein identisch gerenderter erneuter Aufruf muss nicht erneut dupliziert werden; ändert sich der gerenderte Inhalt, wird der neue Inhalt wieder angehängt. Skill-Kontext kann außerdem nach Auto-Compaction wieder angefügt werden. **[Dokumentation; S1]** citeturn4view8

Cursor und JetBrains dokumentieren ihre Aktivierungsregeln, aber in den untersuchten öffentlichen Seiten keine ebenso präzise transaktionale Definition dafür, ob ein editierter Rule-Body mitten in einer bestehenden Conversation sofort, ab dem nächsten Turn oder erst nach einem Reload garantiert gilt. **[Dokumentation; S15,S35,S36]** citeturn22view6turn23view5turn12view2

**Frage zur Erstellung aus Erfahrung.** Hier findet 2026 der stärkste Architekturwandel statt: Instruktionen sind nicht mehr ausschließlich manuell geschriebene Konfiguration, sondern können **aus Agent-Trajektorien vorgeschlagen** werden.

Gemini Auto Memory ist das expliziteste öffentliche System. Es ist standardmäßig experimentell/deaktiviert, analysiert vergangene Sessions im Hintergrund und erzeugt Kandidaten für neue Skills, Patches an bestehenden Skills sowie lokale/globale Memory-Patches. Änderungen werden als Patches in einer Inbox zurückgehalten; der Nutzer kann den kompletten `SKILL.md`-Text lesen, den Skill in User- oder Workspace-Scope promoten, einen Patch anwenden oder verwerfen und Memory-Diffs prüfen. Nichts wird ohne Zustimmung aktiv. **[Dokumentation; S34]** citeturn15search0turn15search3

GitHub Copilot CLI geht ähnlich vor, aber stärker als **Reflection over history**. `/chronicle improve` sucht in der Session-Historie eines Repositorys nach wiederholten Build-/Testfehlern, Nutzerkorrekturen und anderen Reibungssignalen. Es formuliert daraus konkrete Änderungen an `.github/copilot-instructions.md` und zeigt eine Auswahloberfläche; der Nutzer entscheidet, welche Vorschläge übernommen werden. **[Dokumentation; S26]** citeturn18view0 Die aktuelle CLI-Referenz führt zusätzlich `chronicle skills create`, `skills review` und `skills status` für aus beobachteter Nutzung generierte Repository-Skill-Proposals. Die öffentlich detaillierte Dokumentation dieser neueren Unterbefehle ist zum Recherchezeitpunkt knapper als die von `/chronicle improve`; daher sollte aus ihrer Existenz nicht auf einen vollständig dokumentierten Approval-State-Machine-Workflow geschlossen werden. **[Dokumentation; S27]** citeturn17view0

Cursor hat zwei Generationen dieses Musters. Die 2025 eingeführten Editor Memories speicherten projektbezogene Fakten aus Gesprächen und erhielten später User Approval für im Hintergrund generierte Memories. 2026 sind in den aktuellen Cloud-Automations-Dokumenten persistente `MEMORIES.md`-artige Notizen zwischen Runs zentral: der Agent kann veraltete Memories löschen, und der Nutzer kann sie im UI verwalten. **[Dokumentation; S18–S20]** citeturn7view3turn7view4turn15search1 Cursor warnt dabei selbst, dass untrusted input irreführende oder bösartige Memories erzeugen kann, die spätere Runs beeinflussen. **[Dokumentation; S18]** citeturn15search1

Anthropic und OpenAI setzen stärker auf **Generator-Skills** als auf unsichtbare automatische Memory-Promotion. Anthropic Skill Creator sammelt Anforderungen, erzeugt Testfälle, vergleicht Runs und iteriert den Skill; OpenAIs Skill Creator fragt explizit nach Funktion, Triggerbedingungen sowie instruction-only versus script-backed. **[Dokumentation; S3,S13]** citeturn23view12turn22view1 Das ist absichtlich näher an einem überprüfbaren Engineering-Artefakt als an einer ungeprüften Langzeit-Memory.

## Evaluation und Retirement

**Frage zur Evaluation.** Es müssen zwei Evaluationsebenen getrennt werden: **„Wurde die richtige Instruktion aktiviert?“** und **„Hat die Instruktion die Aufgabe verbessert?“**. Ein Skill kann auf der ersten Achse perfekt und auf der zweiten schädlich sein – oder umgekehrt. **[Dokumentation; S3,S13]** citeturn23view12turn22view1

Anthropics Skill Creator ist derzeit die detaillierteste öffentlich dokumentierte Skill-spezifische lokale Evaluationspipeline. Testprompts werden in `evals/evals.json` gesammelt. Bei einem neuen Skill wird derselbe Prompt **mit Skill und ohne Skill** ausgeführt; bei einer Überarbeitung wird die alte Skill-Version gesnapshottet und als Baseline benutzt. Objektiv prüfbare Assertions sollen programmatisch bewertet werden, subjektive Aspekte qualitativ. Der Aggregator berechnet Pass Rate, Zeit, Tokens, Mittelwert/Standardabweichung und Delta. **[Dokumentation; S3]** citeturn23view12 Für rigorosere Versionsvergleiche gibt es einen optionalen Blindvergleich, bei dem ein unabhängiger Agent zwei Outputs ohne Versionslabel beurteilt; Anthropic betont gleichzeitig, dass die Human-Review-Schleife meist ausreichend ist. **[Dokumentation; S3]** citeturn23view13

OpenAI empfiehlt in seinem Skill-Eval-Leitfaden ebenfalls, sowohl **Trigger-Misses/Overtriggering** als auch die eigentliche Aufgabenerfüllung zu prüfen. Ein reproduzierbares Muster ist `codex exec --json --full-auto`, JSONL-Traces zu speichern und deterministische Checks über die Events laufen zu lassen. **[Dokumentation; S13]** citeturn23view0turn22view1 Diese Orientierung auf Trajektorien ist wichtig: Ein korrektes Endergebnis allein zeigt nicht, ob der Skill unnötige Tools, riskante Aktionen oder übermäßige Schritte verursacht hat.

Anthropic weist in seiner allgemeineren Agent-Eval-Dokumentation außerdem darauf hin, dass Agent-Evals nicht nur Endresultate, sondern Transkripte/Trajektorien analysieren sollten und dass saturierte Benchmarks wenig Aussagekraft über weitere Verbesserungen haben. **[Dokumentation; S45]** citeturn0search31

Bei GitHub ist die öffentlich sichtbare Schleife eher **observational** als experimentell: Chronicle sucht nach realer Friktion in bisherigen Sessions. Das ist nützlich zur Hypothesengenerierung, ersetzt aber keine kontrollierte A/B-Messung „mit Instruktion versus ohne Instruktion“. **[Dokumentation; S26]** citeturn18view0 Bei Cursor und JetBrains fand diese Recherche keine herstellerdokumentierte skillspezifische A/B-Eval-Pipeline mit Trigger- und Task-Effect-Metriken auf dem Niveau von Anthropic/OpenAI. **[Dokumentation; S16–S18,S35–S38]** citeturn15search11turn15search2turn23view5turn12view3

Auch die **veröffentlichte Evidenz der Effektivität** bleibt dünner als die Produktbreite suggeriert. pstack beschreibt die Skills als die täglich vom Autor bei Cursor verwendete Engineering-Praxis und Superpowers bezeichnet seine Methodik als funktionierend; beides sind aber Practitioner-Claims, keine kontrollierten plattformübergreifenden Studien. **[Practitioner Report; S39,S40]** citeturn20view0turn20view1 Die Vendor-Eval-Tools zeigen, *wie* Nutzer Wirkungen messen können, liefern aber nicht automatisch den Nachweis, dass eine bestimmte allgemeine Skill-Sammlung über Modelle und Aufgaben hinweg netto positiv wirkt. **[Dokumentation; S3,S13,S45]** citeturn23view12turn22view1turn0search31

Die Forschung liefert bislang besonders starke **negative beziehungsweise Robustheits-Evidenz**. Skill-Inject enthält 202 Injection-Task-Paare und berichtet für getestete Frontier-Agenten Angriffserfolgsraten von bis zu 80 %; die Autoren schließen daraus, dass Skalierung und einfache Eingabefilter alleine das Problem nicht lösen. Das ist ein Preprint und sollte entsprechend nicht als endgültiger Konsens behandelt werden. **[Preprint; S41]** citeturn21search20 SkillJect automatisiert stealthy skill-based prompt injection mithilfe einer geschlossenen Attack/Code/Evaluate-Schleife und berichtet hohe Erfolgsraten über mehrere Coding-Agent-Settings. Auch dies ist ein Preprint. **[Preprint; S42]** citeturn21academia40

**Frage zum Retirement und zu Instruction Decay.** Hier ist OpenAI die deutlichste Primärquelle. In der GPT‑6-Astra-Migrationsdokumentation heißt es sinngemäß: frühere Modelle brauchten stärkere Hinweise zum Lesen von Dokumentation, Testen oder Nachfragen; Astra erledigt Teile davon selbst, sodass dieselben Instruktionen Kontext verbrauchen, redundant testen lassen oder das Modell unnötig einengen können. OpenAI empfiehlt deshalb, `AGENTS.md`-Instruktionen regelmäßig darauf zu prüfen, ob sie noch benötigt werden. **[Dokumentation; S14]** citeturn22view2

Besonders relevant ist OpenAIs Warnung, dass Repository-Skills von unterschiedlichen Modellen verwendet werden: Guidance, die Sol oder Luna hilft, kann GPT‑6 Astra übersteuern. Damit ist „Instruction Decay“ nicht nur Veralten durch geänderte APIs, sondern auch **Capability Drift**: dieselbe Instruktion kann bei einem besseren Modell von hilfreich zu neutral oder schädlich wechseln. **[Dokumentation; S14]** citeturn22view2

Anthropic hat dieses Problem operationalisiert. Claude Codes `prompt-audit` prüft persistente Instruktionen auf Konflikte beziehungsweise Veralterung; der `/claude-api prompt-audit`-Workflow ist ausdrücklich darauf ausgelegt, Anweisungen zu finden, die für ältere Modelle geschrieben wurden, und Änderungen als Diff vorzuschlagen. **[Dokumentation; S1]** citeturn4view6turn23view3

Außerhalb dieser beiden Hersteller ist die dokumentierte Retirement-Praxis deutlich schwächer. Cursor, GitHub, Gemini und JetBrains bieten Update-, Disable-, Delete-, Migration- oder Review-Funktionen, aber in den untersuchten öffentlichen Dokumenten kein allgemeines Feld wie `target_model`, `obsolete_after`, `reviewed_with`, `supersedes` oder eine automatisierte Modellupgrade-Eval-Gate-Semantik für Skills. **[Dokumentation; S16,S18,S22,S27,S34,S35]** citeturn15search11turn17view0turn15search0turn23view5

Die offene Agent-Skills-Spezifikation verstärkt diese Lücke: Skills kennen zwar `name`, `description`, optionale Kompatibilitätsinformationen und experimentelle Tool-Berechtigungen, aber kein normatives Modellversions- oder Retirement-Lifecycle-Feld. **[Spezifikation; S5]** citeturn22view3 Agent Plugins versioniert das **Paketformat**, nicht die Eignung einer Instruktion für eine Modellgeneration. **[Spezifikation; S29]** citeturn20view2

Die Forschung stützt, dass Regressionen bei Änderungen real sind, auch wenn sie noch nicht speziell als standardisierte „Skill Half-Life“ gemessen werden. Eine 2026 aktualisierte Arbeit zu underspecified prompts berichtet, dass unterspezifizierte Prompts bei Modell- oder Promptänderungen etwa doppelt so häufig regressieren und in einzelnen Fällen Genauigkeitseinbußen von über 20 % zeigen. **[Preprint; S43]** citeturn21search5 PromptBridge motiviert Cross-Model-Prompt-Transfer gerade mit der Beobachtung, dass Prompts modellabhängig empfindlich sein können und ein für ein Modell optimierter Prompt nicht selbstverständlich auf ein anderes übertragbar ist. **[Preprint; S44]** citeturn21search1

Der belastbare Befund lautet daher nicht „alle alten Skills verfallen nach N Monaten“, sondern: **Es gibt dokumentierte Modellwechsel-Regressionsrisiken, aber noch keine allgemein akzeptierte Messgröße oder Retirement Policy für die Lebensdauer wiederverwendbarer Agent-Instruktionen.** **[Dokumentation; S1,S14] [Spezifikation; S5,S29] [Preprint; S43,S44]** citeturn22view2turn22view3turn20view2turn21search5turn21search1

## Dissens, Sicherheit und offene Probleme

**Frage zum Dissens.** Die Plattformen unterscheiden sich weniger darin, *ob* wiederverwendbare Instruktionen nützlich sind, sondern darin, **wo sie Vertrauen und Kontrolle ansiedeln**.

Anthropic und OpenAI setzen stark auf **modellgesteuerte Discovery plus progressive Disclosure**. Vorteil: kleine Basiskontexte und composable capabilities. Nachteil: Triggering wird probabilistisch und muss evaluiert werden. **[Dokumentation; S1,S10,S13] [Spezifikation; S5]** citeturn22view3turn22view1 Cursor und JetBrains behalten zusätzlich deterministische Rules mit Always-/Glob-/Manual-Modi, wenn Entwickler keine probabilistische Discovery wünschen. **[Dokumentation; S15,S36]** citeturn22view6turn12view2

Gemini setzt bei Skill-Aktivierung auf ein expliziteres **human-in-the-loop consent model**: Das Modell kann den Skill auswählen, die Aktivierung wird dem Nutzer jedoch vorgelegt. **[Dokumentation; S30,S31]** citeturn14search17turn10search26 MCP Skills formalisiert einen ähnlichen Gedanken noch stärker, indem Approval an den konkreten Digest-verifizierten Ressourcen-Snapshot gebunden wird. **[Spezifikation; S8]** citeturn23view15

Claude Code erlaubt demgegenüber, dass ein Skill mit `allowed-tools` für seinen Aufruf bestimmte Tool-Nutzungen vorab freigibt. Anthropic warnt ausdrücklich, solche Einstellungen bei fremden Projekt-Skills zu prüfen; `allowed-tools` kann auch bei einem per `-p` geöffneten untrusted project wirksam sein. **[Dokumentation; S1]** citeturn4view8 Diese Entscheidung optimiert Reibungsfreiheit, vergrößert aber die Bedeutung der Skill-Supply-Chain.

GitHub nimmt beim offenen Skill-Ökosystem eine konservative Haltung ein: `gh skill` bietet `preview`, warnt aber, dass Skills nicht verifiziert sind und Prompt Injections, versteckte Instruktionen oder schädliche Scripts enthalten können. **[Dokumentation; S22]** citeturn22view9 Cursor und JetBrains beantworten dasselbe Problem eher mit kuratierten beziehungsweise manuell geprüften Marketplaces. **[Dokumentation; S17,S38]** citeturn15search2turn12view3

Die Forschung zeigt, warum diese Differenz relevant ist. Ein Skill besteht gerade aus Text, der **als Instruktion interpretiert werden soll**; damit fehlt die sonst oft angenommene klare Grenze zwischen „Daten aus einer untrusted Quelle“ und „legitimen Instruktionen“. Skill-Inject demonstriert unter realistischen Skill-Dateien hohe Attack-Success-Raten, und SkillJect zeigt, dass bösartige Instruktionen automatisiert so optimiert werden können, dass sie weniger offensichtlich erscheinen. Beide Befunde sind bislang Preprints. **[Preprint; S41,S42]** citeturn21search20turn21academia40

Ein zweiter Dissens betrifft **Prompt versus Code**. Die Vendor-Skill-Guides empfehlen häufig, deterministische oder repetitive Teile in Scripts auszulagern und nur prozedurale/semantische Entscheidungen im Skill-Text zu halten. Anthropic Skill Creator beschreibt `scripts/` genau für deterministic/repetitive tasks; Agent Skills behandelt Scripts als optionale ausführbare Ressourcen. **[Dokumentation; S3] [Spezifikation; S5]** citeturn22view0turn22view3 Das reduziert sprachliche Mehrdeutigkeit, verschiebt aber das Sicherheitsproblem von Prompt-Injection zu Code-/Dependency-/Permission-Risiken.

Ein dritter Dissens betrifft **zentral verwaltete Policy versus portable Repository-Wahrheit**. Cursor Team Rules und GitHub Organization Instructions erlauben Admin-Policy außerhalb des Repositorys; `AGENTS.md` und `.agents/skills` sind dagegen transparent, versionierbar und forkbar mit dem Code. **[Dokumentation; S15,S23,S24]** citeturn22view6turn9view3turn9view4 Es gibt deshalb noch keine branchenweit einheitliche Antwort darauf, welche Ebene im Konfliktfall gewinnen soll.

Ein vierter Dissens betrifft **Selbstverbesserung**. Gemini Auto Memory zieht eine harte Review-Grenze vor jede aktive Änderung. GitHub Chronicle lässt den Nutzer ebenfalls konkrete Empfehlungen auswählen. Cursor Automations dürfen dagegen selbst veraltete Memory-Dateien löschen beziehungsweise persistente Memories schreiben, weshalb Cursor explizit vor Memory Poisoning durch untrusted input warnt. **[Dokumentation; S18,S26,S34]** citeturn15search1turn18view0turn15search0 Das ist ein fundamentaler Trade-off zwischen Adaptivität und Veränderungskontrolle.

**Offenes Problem: Provenance und Signaturen.** Content-Digests lösen Integrität nach Discovery, aber nicht Publisher-Authentizität. Agent Skills hat keine portable Signatur; Agent Plugins 1.0 standardisiert ebenfalls keine Publisher-Signatur; GitHub klassifiziert heruntergeladene Skills ausdrücklich als unverifiziert. Ein interoperables Provenance-/Signature-Modell ist daher offen. **[Spezifikation; S5,S8,S29] [Dokumentation; S22]** citeturn23view15turn22view9turn20view2

**Offenes Problem: Version und Session-Reproduzierbarkeit.** Ein Git-Commit, ein Marketplace-Release, ein API-Skill-Version-Identifier und ein in einer laufenden Session bereits geladener Skill sind vier verschiedene Zustände. Nur wenige Systeme definieren präzise, welcher Zustand einen historischen Agent-Run reproduziert. MCP Skills’ Digest-Snapshot ist hierfür ein wichtiger Baustein, aber kein allgemeiner cross-platform Run Manifest Standard. **[Spezifikation; S8] [Dokumentation; S11,S12,S27,S33]** citeturn23view15turn4view0turn17view0turn14search2

**Offenes Problem: Trigger-Evaluation als Information Retrieval.** Description-Texte fungieren faktisch als Retrieval-Keys, aber der Standard spezifiziert weder Precision/Recall-Ziele noch Negativbeispiele, Confusion Sets oder eine Referenz-Eval. Anthropic/OpenAI stellen praktische lokale Methoden bereit, jedoch keine gemeinsame Benchmark. **[Spezifikation; S5] [Dokumentation; S3,S13]** citeturn22view3turn23view12turn22view1

**Offenes Problem: kausale Wirkung.** „Skill wurde benutzt und die Aufgabe gelang“ beweist nicht, dass der Skill geholfen hat. With/without-skill Baselines wie im Anthropic Skill Creator sind derzeit deutlich näher an einer kausalen Prüfung als Telemetrie, Marketplace-Popularität oder Session-Reflection. **[Dokumentation; S3,S17,S26]** citeturn23view12turn7view2turn18view0

**Offenes Problem: Modellkompatibilität.** Das portable Format kann denselben Skill leicht auf viele Harnesses verteilen, enthält aber gerade kein standardisiertes Zielmodell. OpenAIs GPT‑6-Astra-Hinweise zeigen, dass Portabilität der Datei nicht Portabilität des Verhaltens garantiert. **[Spezifikation; S5] [Dokumentation; S14]** citeturn22view2turn22view3

**Offenes Problem: Retirement und „Instruction Debt“.** Es fehlen gemeinsame Felder und Prozesse für „war für Modell X nötig“, „zuletzt mit Modell Y evaluiert“, „nach Datum/Capability Z neu testen“ und „ersetzt durch“. Anthropic und OpenAI haben Audit-Praktiken, die offenen Formate jedoch keinen entsprechenden Lifecycle-Vertrag. **[Dokumentation; S1,S14] [Spezifikation; S5,S29]** citeturn23view3turn22view2turn20view2

**Offenes Problem: selbstlernende Instructions als persistente Angriffsfläche.** Sobald eine einmalige Prompt Injection in Memory oder eine neu generierte Skill-Regel überführt wird, kann ein session-scoped Angriff zu persistentem Verhalten werden. Cursor warnt ausdrücklich vor diesem Mechanismus bei Automation Memories; Gemini reduziert ihn durch Review-before-apply. Die Forschung zu Skill-Injection macht deutlich, dass ein solches Persistenzmodell als Supply-Chain-/Authorization-Problem und nicht lediglich als Prompt-Qualitätsproblem behandelt werden muss. **[Dokumentation; S18,S34] [Preprint; S41,S42]** citeturn15search1turn15search0turn21search20turn21academia40

## Quellenverzeichnis und BibTeX

**[S1] [Dokumentation]** Anthropic. *Extend Claude with skills*. Claude Code Docs. Laufend aktualisierte Dokumentation; kein verlässliches Publikationsdatum auf der abgerufenen Seite ausgewiesen. URL: https://code.claude.com/docs/en/skills. Zugriff: 2026-10-19. citeturn14search12turn23view2

**[S2] [Dokumentation]** Anthropic. *Create a marketplace*. Claude Code Docs. Laufend aktualisierte Dokumentation. URL: https://code.claude.com/docs/en/plugin-marketplaces. Zugriff: 2026-10-19. citeturn22view8

**[S3] [Dokumentation]** Anthropic. *skill-creator/SKILL.md*. `anthropics/skills`, GitHub. Repository-Hauptzweig, Stand 2026-10-19. URL: https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md. Zugriff: 2026-10-19. citeturn22view0turn23view12turn23view13

**[S4] [Dokumentation]** Anthropic. *Equipping agents for the real world with Agent Skills*. Engineering at Anthropic. Veröffentlicht 2025-10-16; aktualisiert 2025-12-18. URL: https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills. Zugriff: 2026-10-19. citeturn0search3

**[S5] [Spezifikation]** Agent Skills Project. *Agent Skills Specification*. agentskills.io. Aktuelle Spezifikationsfassung, abgerufen 2026-10-19; auf der Seite kein eindeutiges Publikationsdatum ausgewiesen. URL: https://agentskills.io/specification. Zugriff: 2026-10-19. citeturn22view3

**[S6] [Spezifikation]** Model Context Protocol Project. *Model Context Protocol Specification, 2026-07-28*. modelcontextprotocol.io. 2026-07-28. URL: https://modelcontextprotocol.io/specification/2026-07-28. Zugriff: 2026-10-19. citeturn1search5

**[S7] [Spezifikation]** Model Context Protocol Project. *Understanding MCP servers*. MCP Documentation, Version 2026-07-28. URL: https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts. Zugriff: 2026-10-19. citeturn23view4

**[S8] [Spezifikation]** Model Context Protocol Skills Working Group. *Skills — `io.modelcontextprotocol/skills` Extension*. `modelcontextprotocol/ext-skills`, stable specification. Stable/Fassung 2026, Stand 2026-10-19. URL: https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/stable/skills.mdx. Zugriff: 2026-10-19. citeturn22view4turn23view15

**[S9] [Dokumentation]** Model Context Protocol Skills Working Group. *Skills Working Group meeting notes, April 21, 2026*. MCP Working Group repository/notes. 2026-04-21. Zugriff: 2026-10-19. citeturn1search12

**[S10] [Dokumentation]** OpenAI. *Build skills*. OpenAI Developers / Codex documentation. Laufend aktualisierte Dokumentation, Stand 2026-10-19. URL: https://developers.openai.com/codex/skills/. Zugriff: 2026-10-19. citeturn3view0

**[S11] [Dokumentation]** OpenAI. *Custom instructions with AGENTS.md*. OpenAI Developers, Codex. Laufend aktualisierte Dokumentation, Stand 2026-10-19. URL: https://developers.openai.com/codex/guides/agents-md. Zugriff: 2026-10-19. citeturn3view1turn4view2turn4view3

**[S12] [Dokumentation]** OpenAI. *Skills*. OpenAI API Documentation. Laufend aktualisierte Dokumentation, Stand 2026-10-19. URL: https://developers.openai.com/api/docs/guides/tools-skills. Zugriff: 2026-10-19. citeturn3view3turn4view0turn4view1

**[S13] [Dokumentation]** OpenAI. *Testing Agent Skills Systematically with Evals*. OpenAI Developers. 2026-01-22. URL: https://developers.openai.com/blog/eval-skills. Zugriff: 2026-10-19. citeturn22view1turn23view0

**[S14] [Dokumentation]** Eric Provencher / OpenAI. *Rethinking skills and prompts for GPT-6 Astra*. OpenAI Developers. 2026-09-11. URL: https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra. Zugriff: 2026-10-19. citeturn22view2

**[S15] [Dokumentation]** Cursor / Anysphere. *Rules*. Cursor Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://cursor.com/docs/rules. Zugriff: 2026-10-19. citeturn22view6

**[S16] [Dokumentation]** Cursor / Anysphere. *Agent Skills*. Cursor Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://cursor.com/docs/skills. Zugriff: 2026-10-19. citeturn15search11

**[S17] [Dokumentation]** Cursor / Anysphere. *Plugins*. Cursor Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://cursor.com/docs/plugins. Zugriff: 2026-10-19. citeturn15search2

**[S18] [Dokumentation]** Cursor / Anysphere. *Automations*. Cursor Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://cursor.com/docs/cloud-agent/automations. Zugriff: 2026-10-19. citeturn15search1

**[S19] [Dokumentation]** Cursor / Anysphere. *Cursor 1.0*. Cursor Changelog. 2025-06-04. URL: https://cursor.com/changelog/1-0. Zugriff: 2026-10-19. citeturn6search2turn7view3

**[S20] [Dokumentation]** Cursor / Anysphere. *Cursor 1.2*. Cursor Changelog. 2025-07-03. URL: https://cursor.com/changelog/1-2. Zugriff: 2026-10-19. citeturn6search7turn7view4

**[S21] [Dokumentation]** GitHub. *About agent skills*. GitHub Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://docs.github.com/en/copilot/concepts/agents/about-agent-skills. Zugriff: 2026-10-19. citeturn14search1

**[S22] [Dokumentation]** GitHub. *Adding agent skills for GitHub Copilot*. GitHub Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills. Zugriff: 2026-10-19. citeturn22view9

**[S23] [Dokumentation]** GitHub. *About custom instructions for GitHub Copilot*. GitHub Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://docs.github.com/en/copilot/concepts/customizing-copilot/about-custom-instructions-for-github-copilot. Zugriff: 2026-10-19. citeturn9view3

**[S24] [Dokumentation]** GitHub. *Adding repository custom instructions for GitHub Copilot*. GitHub Docs. Laufend aktualisiert, Stand 2026-10-19. URL: https://docs.github.com/en/copilot/how-tos/custom-instructions/adding-repository-custom-instructions-for-github-copilot. Zugriff: 2026-10-19. citeturn9view4

**[S25] [Dokumentation]** GitHub. *Comparing GitHub Copilot CLI customization features*. GitHub Docs. Stand 2026-10-19. URL: https://docs.github.com/en/copilot/concepts/agents/copilot-cli/comparing-cli-features. Zugriff: 2026-10-19. citeturn14search16turn9view5

**[S26] [Dokumentation]** GitHub. *Using GitHub Copilot CLI session data*. GitHub Docs. Stand 2026-10-19. URL: https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/chronicle. Zugriff: 2026-10-19. citeturn18view0

**[S27] [Dokumentation]** GitHub. *GitHub Copilot CLI command reference*. GitHub Docs. Stand 2026-10-19. URL: https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference. Zugriff: 2026-10-19. citeturn17view0

**[S28] [Dokumentation]** GitHub. *Agent Plugins 1.0 in VS Code, Copilot CLI, and the Copilot app*. GitHub Changelog. 2026-08-12. URL: https://github.blog/changelog/2026-08-12-agent-plugins-1-0-in-vs-code-copilot-cli-and-the-copilot-app/. Zugriff: 2026-10-19. citeturn13search15

**[S29] [Spezifikation]** Agent Plugins Project. *Agent Plugins Specification v1.0.0*. `agentplugins/agent-plugins-spec`, GitHub. Published 2026-08-06. URL: https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.0.0.md. Zugriff: 2026-10-19. citeturn20view2

**[S30] [Dokumentation]** Google / Gemini CLI Project. *Agent Skills*. Gemini CLI Docs. 2026-04-30. URL: https://geminicli.com/docs/cli/skills/. Zugriff: 2026-10-19. citeturn14search17turn23view7

**[S31] [Dokumentation]** Google / Gemini CLI Project. *Managing Agent Skills*. Gemini CLI Docs. 2026-04-30. URL: https://geminicli.com/docs/cli/using-agent-skills/. Zugriff: 2026-10-19. citeturn14search29

**[S32] [Dokumentation]** Google / Gemini CLI Project. *Provide context with GEMINI.md files*. Gemini CLI Docs. 2026-06-18. URL: https://geminicli.com/docs/cli/gemini-md/. Zugriff: 2026-10-19. citeturn22view5

**[S33] [Dokumentation]** Google / Gemini CLI Project. *Extension reference*. Gemini CLI Docs. 2026-05-14. URL: https://geminicli.com/docs/extensions/reference/. Zugriff: 2026-10-19. citeturn14search2turn23view9

**[S34] [Dokumentation]** Google / Gemini CLI Project. *Auto Memory*. Gemini CLI Docs. 2026-05-13. URL: https://geminicli.com/docs/cli/auto-memory/. Zugriff: 2026-10-19. citeturn15search0turn23view8

**[S35] [Dokumentation]** JetBrains. *Skills*. AI Assistant Documentation. Aktualisiert 2026-10-07. URL: https://www.jetbrains.com/help/ai-assistant/agent-skills.html. Zugriff: 2026-10-19. citeturn23view5

**[S36] [Dokumentation]** JetBrains. *Configure project rules*. AI Assistant Documentation. Aktualisiert 2026-05-27. URL: https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html. Zugriff: 2026-10-19. citeturn22view7turn12view2

**[S37] [Dokumentation]** JetBrains. *Agent instructions*. AI Assistant Documentation. Aktualisiert 2026-07-22. URL: https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html. Zugriff: 2026-10-19. citeturn23view6turn12view1

**[S38] [Dokumentation]** Dominique Rolink / JetBrains. *Introducing Skill Manager and Skill Repository*. JetBrains Blog. 2026-04-28. URL: https://blog.jetbrains.com/ai/2026/04/introducing-skill-manager-and-skill-repository/. Zugriff: 2026-10-19. citeturn12view3

**[S39] [Practitioner Report]** Lauren Tan / backnotprop contributors. *pstack — Skills and principles for rigorous AI-assisted engineering*. GitHub repository. Repository-Stand 2026-10-19. URL: https://github.com/backnotprop/pstack. Zugriff: 2026-10-19. citeturn20view0

**[S40] [Practitioner Report]** Jesse Vincent / obra contributors. *Superpowers — An agentic skills framework & software development methodology*. GitHub repository. Repository-Stand 2026-10-19. URL: https://github.com/obra/superpowers. Zugriff: 2026-10-19. citeturn20view1

**[S41] [Preprint]** David Schmotz, Luca Beurer-Kellner, Sahar Abdelnabi, Maksym Andriushchenko. *Skill-Inject: Measuring Agent Vulnerability to Skill File Attacks*. arXiv:2602.20156. 2026-02-23. URL: https://arxiv.org/abs/2602.20156. Zugriff: 2026-10-19. citeturn21search20

**[S42] [Preprint]** Xiaojun Jia, Jie Liao, Simeng Qin, Jindong Gu, Wenqi Ren, Xiaochun Cao, Yang Liu, Philip Torr. *SkillJect: Automating Stealthy Skill-Based Prompt Injection for Coding Agents with Trace-Driven Closed-Loop Refinement*. arXiv:2602.14211. 2026-02-15. URL: https://arxiv.org/abs/2602.14211. Zugriff: 2026-10-19. citeturn21academia40

**[S43] [Preprint]** Mayo et al. *Understanding and Managing Underspecification in LLM Prompts*. arXiv:2505.13360, Version 3. Aktualisiert 2026-04-24. URL: https://arxiv.org/abs/2505.13360. Zugriff: 2026-10-19. citeturn21search5

**[S44] [Preprint]** *PromptBridge: Cross-Model Prompt Transfer for Large Language Models*. arXiv:2512.01420. 2025-12-01. URL: https://arxiv.org/abs/2512.01420. Zugriff: 2026-10-19. citeturn21search1

**[S45] [Dokumentation]** Anthropic. *Demystifying evals for AI agents*. Engineering at Anthropic. 2026-01-09. URL: https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents. Zugriff: 2026-10-19. citeturn0search31

**[S46] [Dokumentation]** Cursor / Anysphere. *Cursor IDE release notes*. Cursor Docs, aktueller Stand 2026-10-19. URL: https://cursor.com/docs/release-notes/ide. Zugriff: 2026-10-19. citeturn15search8

```bibtex
@misc{anthropic_claude_skills_2026,
  author       = {{Anthropic}},
  title        = {Extend Claude with skills},
  howpublished = {Claude Code Docs},
  url          = {https://code.claude.com/docs/en/skills},
  urldate      = {2026-10-19},
  note         = {S1; continuously updated documentation}
}

@misc{anthropic_plugin_marketplaces_2026,
  author       = {{Anthropic}},
  title        = {Create a marketplace},
  howpublished = {Claude Code Docs},
  url          = {https://code.claude.com/docs/en/plugin-marketplaces},
  urldate      = {2026-10-19},
  note         = {S2}
}

@misc{anthropic_skill_creator_2026,
  author       = {{Anthropic}},
  title        = {skill-creator/SKILL.md},
  howpublished = {anthropics/skills, GitHub},
  url          = {https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md},
  urldate      = {2026-10-19},
  note         = {S3; repository main branch}
}

@article{anthropic_agent_skills_2025,
  author  = {{Anthropic}},
  title   = {Equipping agents for the real world with Agent Skills},
  journal = {Engineering at Anthropic},
  date    = {2025-10-16},
  url     = {https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills},
  urldate = {2026-10-19},
  note    = {S4; updated 2025-12-18}
}

@misc{agentskills_spec_2026,
  author       = {{Agent Skills Project}},
  title        = {Agent Skills Specification},
  howpublished = {agentskills.io},
  url          = {https://agentskills.io/specification},
  urldate      = {2026-10-19},
  note         = {S5}
}

@misc{mcp_spec_20260728,
  author       = {{Model Context Protocol Project}},
  title        = {Model Context Protocol Specification, 2026-07-28},
  date         = {2026-07-28},
  howpublished = {modelcontextprotocol.io},
  url          = {https://modelcontextprotocol.io/specification/2026-07-28},
  urldate      = {2026-10-19},
  note         = {S6}
}

@misc{mcp_server_concepts_2026,
  author       = {{Model Context Protocol Project}},
  title        = {Understanding MCP servers},
  date         = {2026-07-28},
  howpublished = {Model Context Protocol Documentation},
  url          = {https://modelcontextprotocol.io/docs/2026-07-28/learn/server-concepts},
  urldate      = {2026-10-19},
  note         = {S7}
}

@misc{mcp_skills_extension_2026,
  author       = {{Model Context Protocol Skills Working Group}},
  title        = {Skills: io.modelcontextprotocol/skills Extension},
  howpublished = {modelcontextprotocol/ext-skills, GitHub},
  url          = {https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/stable/skills.mdx},
  urldate      = {2026-10-19},
  note         = {S8; stable specification}
}

@misc{mcp_skills_wg_notes_2026,
  author       = {{Model Context Protocol Skills Working Group}},
  title        = {Skills Working Group Meeting Notes, April 21, 2026},
  date         = {2026-04-21},
  howpublished = {MCP Working Group repository},
  urldate      = {2026-10-19},
  note         = {S9}
}

@misc{openai_build_skills_2026,
  author       = {{OpenAI}},
  title        = {Build skills},
  howpublished = {OpenAI Developers},
  url          = {https://developers.openai.com/codex/skills/},
  urldate      = {2026-10-19},
  note         = {S10}
}

@misc{openai_agents_md_2026,
  author       = {{OpenAI}},
  title        = {Custom instructions with AGENTS.md},
  howpublished = {OpenAI Developers},
  url          = {https://developers.openai.com/codex/guides/agents-md},
  urldate      = {2026-10-19},
  note         = {S11}
}

@misc{openai_api_skills_2026,
  author       = {{OpenAI}},
  title        = {Skills},
  howpublished = {OpenAI API Documentation},
  url          = {https://developers.openai.com/api/docs/guides/tools-skills},
  urldate      = {2026-10-19},
  note         = {S12}
}

@article{openai_eval_skills_2026,
  author  = {{OpenAI}},
  title   = {Testing Agent Skills Systematically with Evals},
  journal = {OpenAI Developers},
  date    = {2026-01-22},
  url     = {https://developers.openai.com/blog/eval-skills},
  urldate = {2026-10-19},
  note    = {S13}
}

@article{provencher_rethinking_skills_2026,
  author  = {Eric Provencher},
  title   = {Rethinking skills and prompts for GPT-6 Astra},
  journal = {OpenAI Developers},
  date    = {2026-09-11},
  url     = {https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra},
  urldate = {2026-10-19},
  note    = {S14}
}

@misc{cursor_rules_2026,
  author       = {{Cursor / Anysphere}},
  title        = {Rules},
  howpublished = {Cursor Docs},
  url          = {https://cursor.com/docs/rules},
  urldate      = {2026-10-19},
  note         = {S15}
}

@misc{cursor_skills_2026,
  author       = {{Cursor / Anysphere}},
  title        = {Agent Skills},
  howpublished = {Cursor Docs},
  url          = {https://cursor.com/docs/skills},
  urldate      = {2026-10-19},
  note         = {S16}
}

@misc{cursor_plugins_2026,
  author       = {{Cursor / Anysphere}},
  title        = {Plugins},
  howpublished = {Cursor Docs},
  url          = {https://cursor.com/docs/plugins},
  urldate      = {2026-10-19},
  note         = {S17}
}

@misc{cursor_automations_2026,
  author       = {{Cursor / Anysphere}},
  title        = {Automations},
  howpublished = {Cursor Docs},
  url          = {https://cursor.com/docs/cloud-agent/automations},
  urldate      = {2026-10-19},
  note         = {S18}
}

@misc{cursor_1_0_2025,
  author       = {{Cursor / Anysphere}},
  title        = {Cursor 1.0},
  date         = {2025-06-04},
  howpublished = {Cursor Changelog},
  url          = {https://cursor.com/changelog/1-0},
  urldate      = {2026-10-19},
  note         = {S19}
}

@misc{cursor_1_2_2025,
  author       = {{Cursor / Anysphere}},
  title        = {Cursor 1.2},
  date         = {2025-07-03},
  howpublished = {Cursor Changelog},
  url          = {https://cursor.com/changelog/1-2},
  urldate      = {2026-10-19},
  note         = {S20}
}

@misc{github_about_agent_skills_2026,
  author       = {{GitHub}},
  title        = {About agent skills},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/concepts/agents/about-agent-skills},
  urldate      = {2026-10-19},
  note         = {S21}
}

@misc{github_add_agent_skills_2026,
  author       = {{GitHub}},
  title        = {Adding agent skills for GitHub Copilot},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills},
  urldate      = {2026-10-19},
  note         = {S22}
}

@misc{github_custom_instructions_2026,
  author       = {{GitHub}},
  title        = {About custom instructions for GitHub Copilot},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/concepts/customizing-copilot/about-custom-instructions-for-github-copilot},
  urldate      = {2026-10-19},
  note         = {S23}
}

@misc{github_repo_instructions_2026,
  author       = {{GitHub}},
  title        = {Adding repository custom instructions for GitHub Copilot},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/how-tos/custom-instructions/adding-repository-custom-instructions-for-github-copilot},
  urldate      = {2026-10-19},
  note         = {S24}
}

@misc{github_cli_customization_2026,
  author       = {{GitHub}},
  title        = {Comparing GitHub Copilot CLI customization features},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/concepts/agents/copilot-cli/comparing-cli-features},
  urldate      = {2026-10-19},
  note         = {S25}
}

@misc{github_chronicle_2026,
  author       = {{GitHub}},
  title        = {Using GitHub Copilot CLI session data},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/chronicle},
  urldate      = {2026-10-19},
  note         = {S26}
}

@misc{github_copilot_cli_reference_2026,
  author       = {{GitHub}},
  title        = {GitHub Copilot CLI command reference},
  howpublished = {GitHub Docs},
  url          = {https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference},
  urldate      = {2026-10-19},
  note         = {S27}
}

@misc{github_agent_plugins_2026,
  author       = {{GitHub}},
  title        = {Agent Plugins 1.0 in VS Code, Copilot CLI, and the Copilot app},
  date         = {2026-08-12},
  howpublished = {GitHub Changelog},
  url          = {https://github.blog/changelog/2026-08-12-agent-plugins-1-0-in-vs-code-copilot-cli-and-the-copilot-app/},
  urldate      = {2026-10-19},
  note         = {S28}
}

@misc{agent_plugins_spec_2026,
  author       = {{Agent Plugins Project}},
  title        = {Agent Plugins Specification v1.0.0},
  date         = {2026-08-06},
  howpublished = {GitHub},
  url          = {https://github.com/agentplugins/agent-plugins-spec/blob/main/spec/1.0.0.md},
  urldate      = {2026-10-19},
  note         = {S29}
}

@misc{gemini_agent_skills_2026,
  author       = {{Google / Gemini CLI Project}},
  title        = {Agent Skills},
  date         = {2026-04-30},
  howpublished = {Gemini CLI Docs},
  url          = {https://geminicli.com/docs/cli/skills/},
  urldate      = {2026-10-19},
  note         = {S30}
}

@misc{gemini_manage_skills_2026,
  author       = {{Google / Gemini CLI Project}},
  title        = {Managing Agent Skills},
  date         = {2026-04-30},
  howpublished = {Gemini CLI Docs},
  url          = {https://geminicli.com/docs/cli/using-agent-skills/},
  urldate      = {2026-10-19},
  note         = {S31}
}

@misc{gemini_md_2026,
  author       = {{Google / Gemini CLI Project}},
  title        = {Provide context with GEMINI.md files},
  date         = {2026-06-18},
  howpublished = {Gemini CLI Docs},
  url          = {https://geminicli.com/docs/cli/gemini-md/},
  urldate      = {2026-10-19},
  note         = {S32}
}

@misc{gemini_extension_reference_2026,
  author       = {{Google / Gemini CLI Project}},
  title        = {Extension reference},
  date         = {2026-05-14},
  howpublished = {Gemini CLI Docs},
  url          = {https://geminicli.com/docs/extensions/reference/},
  urldate      = {2026-10-19},
  note         = {S33}
}

@misc{gemini_auto_memory_2026,
  author       = {{Google / Gemini CLI Project}},
  title        = {Auto Memory},
  date         = {2026-05-13},
  howpublished = {Gemini CLI Docs},
  url          = {https://geminicli.com/docs/cli/auto-memory/},
  urldate      = {2026-10-19},
  note         = {S34}
}

@misc{jetbrains_skills_2026,
  author       = {{JetBrains}},
  title        = {Skills},
  date         = {2026-10-07},
  howpublished = {AI Assistant Documentation},
  url          = {https://www.jetbrains.com/help/ai-assistant/agent-skills.html},
  urldate      = {2026-10-19},
  note         = {S35}
}

@misc{jetbrains_project_rules_2026,
  author       = {{JetBrains}},
  title        = {Configure project rules},
  date         = {2026-05-27},
  howpublished = {AI Assistant Documentation},
  url          = {https://www.jetbrains.com/help/ai-assistant/configure-project-rules.html},
  urldate      = {2026-10-19},
  note         = {S36}
}

@misc{jetbrains_agent_instructions_2026,
  author       = {{JetBrains}},
  title        = {Agent instructions},
  date         = {2026-07-22},
  howpublished = {AI Assistant Documentation},
  url          = {https://www.jetbrains.com/help/ai-assistant/configure-agent-behavior.html},
  urldate      = {2026-10-19},
  note         = {S37}
}

@article{rolink_jetbrains_skill_manager_2026,
  author  = {Dominique Rolink},
  title   = {Introducing Skill Manager and Skill Repository},
  journal = {JetBrains Blog},
  date    = {2026-04-28},
  url     = {https://blog.jetbrains.com/ai/2026/04/introducing-skill-manager-and-skill-repository/},
  urldate = {2026-10-19},
  note    = {S38}
}

@misc{tan_pstack_2026,
  author       = {Lauren Tan and {pstack contributors}},
  title        = {pstack: Skills and principles for rigorous AI-assisted engineering},
  howpublished = {GitHub},
  url          = {https://github.com/backnotprop/pstack},
  urldate      = {2026-10-19},
  note         = {S39; practitioner repository}
}

@misc{vincent_superpowers_2026,
  author       = {Jesse Vincent and {Superpowers contributors}},
  title        = {Superpowers: An agentic skills framework and software development methodology},
  howpublished = {GitHub},
  url          = {https://github.com/obra/superpowers},
  urldate      = {2026-10-19},
  note         = {S40; practitioner repository}
}

@article{schmotz_skillinject_2026,
  author        = {David Schmotz and Luca Beurer-Kellner and Sahar Abdelnabi and Maksym Andriushchenko},
  title         = {Skill-Inject: Measuring Agent Vulnerability to Skill File Attacks},
  journal       = {arXiv preprint arXiv:2602.20156},
  date          = {2026-02-23},
  eprint        = {2602.20156},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2602.20156},
  urldate       = {2026-10-19},
  note          = {S41}
}

@article{jia_skillject_2026,
  author        = {Xiaojun Jia and Jie Liao and Simeng Qin and Jindong Gu and Wenqi Ren and Xiaochun Cao and Yang Liu and Philip Torr},
  title         = {SkillJect: Automating Stealthy Skill-Based Prompt Injection for Coding Agents with Trace-Driven Closed-Loop Refinement},
  journal       = {arXiv preprint arXiv:2602.14211},
  date          = {2026-02-15},
  eprint        = {2602.14211},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2602.14211},
  urldate       = {2026-10-19},
  note          = {S42}
}

@article{underspecification_2026,
  author        = {{Mayo et al.}},
  title         = {Understanding and Managing Underspecification in LLM Prompts},
  journal       = {arXiv preprint arXiv:2505.13360},
  year          = {2026},
  eprint        = {2505.13360},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2505.13360},
  urldate       = {2026-10-19},
  note          = {S43; version 3, updated 2026-04-24}
}

@article{promptbridge_2025,
  title         = {PromptBridge: Cross-Model Prompt Transfer for Large Language Models},
  journal       = {arXiv preprint arXiv:2512.01420},
  date          = {2025-12-01},
  eprint        = {2512.01420},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2512.01420},
  urldate       = {2026-10-19},
  note          = {S44}
}

@article{anthropic_agent_evals_2026,
  author  = {{Anthropic}},
  title   = {Demystifying evals for AI agents},
  journal = {Engineering at Anthropic},
  date    = {2026-01-09},
  url     = {https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents},
  urldate = {2026-10-19},
  note    = {S45}
}

@misc{cursor_ide_release_notes_2026,
  author       = {{Cursor / Anysphere}},
  title        = {Cursor IDE release notes},
  howpublished = {Cursor Docs},
  url          = {https://cursor.com/docs/release-notes/ide},
  urldate      = {2026-10-19},
  note         = {S46}
}
```
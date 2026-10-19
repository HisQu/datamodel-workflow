# Günstige und effiziente Agent-Sessions über geteilte, forkbare Chat-Threads

**Stand: 19. Oktober 2026**

## Kernergebnis und empfohlene Architektur

Für das beschriebene System sollte die **serverseitige, append-only Thread-Historie die einzige kanonische Wahrheit** bleiben. Claude-Code-, Codex-, OpenCode-, ACP- oder API-Sessions sollten ausschließlich als **wegwerfbare Ausführungscaches** behandelt werden. Das passt gut zu den heutigen Agent-Harnesses: Claude Code kann Sessions fortsetzen oder als neue Session forken; Codex kennt Resume/Fork/Compaction als explizite Lifecycle-Zustände; OpenCode speichert Session-Zustand lokal, unterstützt Forks und automatische Compaction; und ACP hat inzwischen `session/resume` sowie Usage-Telemetrie standardisiert. Ein portables „forke exakt an beliebigem Chat-Eintrag“ bietet ACP dagegen noch nicht als belastbaren Standard: `session/fork` ist am 19. Oktober 2026 weiterhin **Draft**, und das RFD erwähnt einen Fork an einer bestimmten Message erst als mögliche spätere Erweiterung. citeturn21view1turn21view5turn21view4 fileciteturn5file0L1-L12 fileciteturn8file6L121-L132

Daraus ergibt sich als zentrale Policy:

| Situation | Empfohlene Aktion |
|---|---|
| Derselbe Thread-Head, derselbe Rechner/Agent, kompatible Umgebung, Session noch vorhanden | **Native Session weiterverwenden** |
| Prozess weg, Agent kann dieselbe Session persistent wiederherstellen | **ACP `session/resume`** bevorzugen |
| `session/load` und `session/resume` stehen beide zur Verfügung | **Resume bevorzugen**, wenn kein History-Replay für die UI benötigt wird |
| Neuer Branch am aktuellen Agent-Head und Agent bietet zuverlässiges natives Forking | **Native Fork-Optimierung** zulassen |
| Fork an einem beliebigen älteren Log-Eintrag | **Neue Session aus kanonischem Log rekonstruieren** |
| Übergabe auf anderen PC, Provider oder Modell | **Hybrid-Rebuild** aus State Capsule + exakten Referenzen + jüngstem Tail |
| Kontext nähert sich dem Limit, aber Session ist noch fachlich wertvoll | **Strukturierte Compaction**, nicht bloß freie Zusammenfassung |
| Toolset/Systemprompt/Modell oder relevante Workspace-Identität ändern sich stark | Session grundsätzlich als **cache-invalid** betrachten und neu bewerten |

Die wichtigste Trennung ist dabei:

> **Thread State ≠ Agent Session ≠ Provider Prompt Cache.**

Der Thread State ist dauerhaft und autoritativ. Eine Agent Session ist ein wiederherstellbarer semantischer Cache. Der Provider Prompt Cache ist nochmals eine darunterliegende, nicht garantierte KV-Cache-Optimierung mit eigener TTL und Prefix-Identität. OpenAI weist ausdrücklich darauf hin, dass selbst die Wiederverwendung von Kontext innerhalb einer Session **keinen Cache-Hit garantiert**; entscheidend ist der tatsächlich gerenderte, identische Prefix. citeturn19view0

Ich würde jede lokale Agent-Session deshalb gegen einen **Session Compatibility Key** registrieren, ungefähr:

```text
session_cache_key =
  thread_id
  + canonical_head_entry_id
  + provider
  + model
  + agent_harness
  + agent_harness_version
  + workspace_identity
  + cwd
  + instruction_bundle_hash
  + tool_schema_hash
  + artifact_manifest_hash
  + relevant_model_settings_hash
```

`canonical_head_entry_id` ist besonders wichtig: Eine Session darf nur linear weiterverwendet werden, wenn ihr bekannter Log-Head ein Ancestor des neuen Turns ist und seitdem kein konkurrierender Fork den semantischen Zustand verändert hat. Eine bestehende Session sollte niemals heimlich zum Wahrheitszustand werden.

## Wie aktuelle Agent-Harnesses Sessions behandeln und was ACP wirklich garantiert

### Claude Code

Claude Code hat heute die klarsten direkt nutzbaren Semantiken. `--continue` beziehungsweise `--resume` öffnen die bestehende Unterhaltung unter **derselben Session-ID** und hängen neue Nachrichten an; `--fork-session` beziehungsweise `/branch` kopiert die bisherige Historie in eine **neue Session-ID**, ohne den Ursprung zu verändern. citeturn21view1

Das Kontextmanagement ist ebenfalls relevant für einen Orchestrator. Claude Code entfernt bei wachsendem Kontext zuerst ältere Tool-Ausgaben und fasst anschließend die Unterhaltung zusammen. Anthropic warnt explizit davor, dass dabei detaillierte frühe Anweisungen verloren gehen können. Persistente Regeln sollen deshalb in `CLAUDE.md` liegen. `/compact` kann mit einem Fokus versehen werden, und eine `Compact Instructions`-Sektion kann steuern, was erhalten werden soll. MCP-Tooldefinitionen werden zudem standardmäßig verzögert geladen, sodass nicht jede vollständige Tooldefinition permanent Kontext beansprucht. citeturn21view1

Für Integrationen besonders nützlich: Claude Code besitzt `PreCompact`- und `PostCompact`-Hooks. Vor der Kompaktierung kann ein Hook eingreifen; nachher liefert `PostCompact` sogar das Feld `compact_summary`. Damit kann ein Orchestrator eine vom Harness erzeugte Zusammenfassung protokollieren, mit dem kanonischen Log verknüpfen und gegebenenfalls gegen eigene Invarianten validieren. citeturn21view2

Claude Code ist daher ein gutes Beispiel dafür, warum **Agent-Compaction nicht automatisch serverseitige Compaction ersetzen sollte**: Der Harness optimiert seinen eigenen Kontext, während Ihr Server zusätzlich die exakten, portablen Fakten erhalten muss.

### Codex

Der aktuelle OpenAI-Codex-Code behandelt `Startup`, `Resume`, `Clear`, `Compact` und `Fork` ausdrücklich als unterschiedliche Session-Startquellen. fileciteturn5file0L1-L12 Der TUI-Code bietet sowohl „resume a saved chat“ als auch „fork the current chat“. fileciteturn6file0L1-L16

Codex beschreibt `/compact` im Quellcode als das Zusammenfassen der Unterhaltung, um das Kontextlimit nicht zu erreichen. fileciteturn5file11L196-L207 Zugleich besitzt Codex einen expliziten Pfad `reconstruct_history_from_rollout`, dessen Kommentar beschreibt, dass daraus sowohl die rekonstruierte History als auch Resume-/Fork-Hydration-Metadaten entstehen. fileciteturn5file7L125-L136

Architektonisch ist das Ihrem Zielbild sehr ähnlich: persistierte Rollout-/Transcript-Daten sind rekonstruierbarer Zustand; der laufende Agentprozess ist nicht die einzige Wahrheit.

### OpenCode

OpenCode verwendet einen versteckten **Compaction-Agenten**, der langen Kontext automatisch auf eine kleinere Zusammenfassung reduziert. Zusätzlich gibt es einen separaten Summary-Agenten; Subagents besitzen Child-Sessions, zwischen denen in der UI navigiert werden kann. citeturn15search0

Die aktuelle Codebasis enthält einen expliziten TUI-Befehl „Fork session“. fileciteturn8file6L121-L132 OpenCodes ACP-Implementierung akzeptiert MCP-Konfiguration bei `session/new`, `session/load`, `session/resume` und `session/fork`. fileciteturn8file10L220-L230 Die Konfiguration kennt außerdem Compaction-Parameter wie `auto`, `prune` und einen reservierten Token-Puffer, der verhindern soll, dass während der Compaction bereits das Kontextfenster überläuft. fileciteturn9file4L62-L80

OpenCode persistiert Session- und Message-Daten lokal im Anwendungsdatenverzeichnis und trennt dabei projektspezifische Storage-Bereiche. citeturn13search11 Auch hier sollte ein übergeordneter kollaborativer Dienst diese Persistenz deshalb als lokalen Accelerator, nicht als gemeinsame Wahrheit behandeln.

### T3 Code

T3 Code ist für Ihre Fragestellung besonders interessant, weil sein Provider-Layer ACPs Unterschied zwischen **Load und Resume** bereits explizit operationalisiert. Der `effect-acp`-Client besitzt `forkSession` und `resumeSession`. fileciteturn0file2L32-L55

Noch deutlicher ist der aktuelle Antigravity-Adapter: Im Code steht sinngemäß, dass beim Laden die Tool-History wieder abgespielt wird, während Resume die Session **ohne diesen Replay** wiederherstellt; deshalb setzt der Adapter `preferResumeSession: true`. fileciteturn2file11L157-L167 Der Runtime-Layer unterscheidet entsprechend zwischen einer Resume-Session-ID und den Methoden `load` beziehungsweise `resume`. fileciteturn2file1L12-L22

T3 testet außerdem explizit Claude-Szenarien mit `resumeSessionAt` und `forkSession`, also genau die lokalen Rollback/Fork-Fälle, die bei einer kollaborativen Thread-Struktur auftreten. fileciteturn2file7L104-L115

Das Muster ist bemerkenswert: **„Resume, sofern möglich; Replay nur, wenn nötig“** ist nicht bloß theoretisch, sondern wird bereits in einem modernen Multi-Agent-Harness implementiert.

### Was Sie über ACP abstrahieren können

ACP `session/resume` ist seit dem 22. April 2026 stabil. Sein ausdrücklich definierter Unterschied zu `session/load` ist, dass Resume eine bestehende Session wieder verbindet, **ohne die Unterhaltung erneut an den Client zu replayen**. Das macht Resume zur effizienteren primitiven Operation, sofern der Agent seinen Zustand selbst rekonstruieren kann. citeturn21view5

ACP `session/fork` ist dagegen aktuell noch Draft. Der Agent muss die Fähigkeit über `session: { fork: {} }` bekanntgeben. Der heutige Request nimmt eine Session-ID sowie unter anderem `cwd` und MCP-Server und liefert eine sofort aktive neue Session zurück. Ein Fork an einer bestimmten Message-ID wird im RFD lediglich als denkbare spätere Erweiterung beschrieben. citeturn21view4

Deshalb sollte ein Orchestrator **nicht** voraussetzen, dass ACP heute einen beliebigen serverseitigen Thread-Fork nativ abbilden kann.

ACP `usage_update` ist mittlerweile stabil und kann `used`, Kontextgröße sowie optional kumulative Kosten liefern. Der Standard empfiehlt sogar Kontext-Warnstufen: unter 75 % Normalbetrieb, 75–90 % Hinweis, 90–95 % stärkere Empfehlung für neue Session oder Summary, über 95 % Warnung vor möglichem nächsten Fehler. Kosten sind jedoch optional, und ACP definiert derzeit bewusst keine vollständige standardisierte Per-Turn-Tokenabrechnung in diesem Signal. citeturn21view3

**Praktische Konsequenz:** ACP ist eine gute Lifecycle-/Transportabstraktion, aber Ihr Orchestrator braucht weiterhin eigene Logik für Branching, exakten Replay, Compaction-Artefakte, Per-Turn-Kosten und Provider-Cache-Metriken.

## Prompt-Caching bei Anthropic, OpenAI und Gemini

Der wichtigste gemeinsame Grundsatz aller drei Provider ist identisch:

> **Stabile, große gemeinsame Inhalte nach vorne; variable Inhalte nach hinten; bereits vorhandene Prefix-Inhalte niemals unnötig umschreiben.**

Das ist nicht lediglich ästhetische Prompt-Organisation. Prompt-Caches speichern berechneten Modellzustand für einen **Prefix**. Eine Änderung weit vorne kann daher wesentlich mehr Cache-Wiederverwendung zerstören als eine Änderung ganz hinten. OpenAI beschreibt explizit, dass der gesamte gerenderte Prefix einschließlich eigener Instruktionen, Tooldefinitionen, Developer-Messages und Conversation History übereinstimmen muss. Anthropic verwendet eine Hierarchie `tools → system → messages`; Google empfiehlt ebenfalls, große gemeinsame Inhalte am Anfang zu platzieren. citeturn19view0turn18view0turn19view6

### Providervergleich

| Provider | Wichtige Regeln | Lebensdauer / Preislogik | Konsequenz für Threads |
|---|---|---|---|
| **Anthropic** | Automatisches Caching oder explizite `cache_control`-Breakpoints; Prefix-Reihenfolge `tools → system → messages`; bis zu vier Breakpoints; 20-Block-Lookback. citeturn18view0 | Standard-TTL 5 Min., Hit verlängert sie; optional 1 h. Bei Sonnet 5.5 kostet ein 5-Min.-Write 1,25× Basisinput, 1-h-Write 2×, ein Hit 0,05×. citeturn18view0 | Sehr geeignet für laufende append-only Chats; bei stark variablem Suffix expliziten Breakpoint **vor** dem variablen Teil setzen. |
| **OpenAI** | Prompt-Caching auf unterstützten Modellen standardmäßig aktiv; exakter gerenderter Prefix zählt. GPT-5.6+ unterstützt implizite oder explizite Breakpoints. Toolreihenfolge/-schema und relevante Request-Einstellungen beeinflussen den Prefix. citeturn19view0turn19view3 | GPT-5.6+ hat mindestens 30 Min. ab letztem Write/Reuse; ältere Modelle besitzen `in_memory` oder modellabhängig `24h`. Caches liegen maschinenlokal. citeturn19view1turn19view2 | Conversation History unverändert append-only halten; Compaction bewusst an Epoch-Grenzen durchführen. |
| **Gemini Developer API** | Implicit caching ab Gemini 2.5 standardmäßig aktiv; sowohl stateful als auch stateless. Gemeinsame große Inhalte zuerst, ähnliche Requests zeitnah senden. citeturn19view6 | Die öffentliche Gemini-API-Doku verspricht für implizites Caching **keine konkrete TTL**; sie formuliert nur zeitliche Nähe als Optimierung. Minimum aktuell 2.048 Tokens bei Gemini 2.5 und 4.096 bei neueren aufgeführten Modellen. citeturn19view6 | Cache als Opportunität behandeln, niemals als Session-Persistenz. |
| **Gemini Enterprise / Google Cloud** | Impliziter und expliziter Cache verfügbar; `cachedContentTokenCount` messbar. citeturn19view7 | Implizite Hits erhalten laut aktueller Enterprise-Doku 90 % Rabatt; Prefixe laufen spätestens 24 h nach Erzeugung ab, die meisten früher. citeturn19view7 | Gut für große gemeinsame Dokumentpakete; langlebige Wiederverwendung trotzdem nicht voraussetzen. |

Anthropic ist besonders transparent: Mit automatischem Caching wandert der Cachepunkt bei einer wachsenden Conversation nach vorne; vorherige Turns werden gelesen, nur neu angehängte Inhalte neu verarbeitet und anschließend gecacht. Gleichzeitig gibt es einen wichtigen Fallstrick: Befindet sich ein Timestamp oder anderer ständig variierender Block vor dem Breakpoint, wird dessen Hash jedes Mal anders. Anthropic empfiehlt dann ausdrücklich, den Breakpoint an den letzten tatsächlich identischen Block zu verlegen. citeturn18view0

OpenAI gibt dieselbe Empfehlung in anderer Form: Multi-Turn-History soll **angehängt und nicht umgeschrieben** werden; Summarization, Compaction oder Truncation können den Prefix ändern und Cache-Reuse zurücksetzen. GPT-5.6+ erlaubt deshalb gezielt explizite Breakpoints nach stabilem Content. citeturn19view2turn19view3turn19view5 OpenAI kann bekannte statische Kontexte außerdem vorwärmen, ohne bereits eine normale Modellantwort zu generieren. citeturn19view4

### Empfohlenes Prompt-Layout

Für API-basierte Agents würde ich logisch folgende Ebenen erzeugen:

```text
┌──────────────────────────────────────────────┐
│ A. Provider-/Modellkonfiguration             │
│    Modell, reasoning defaults, output schema │
├──────────────────────────────────────────────┤
│ B. STABILE TOOLS                             │
│    deterministisch sortierte Schemas         │
├──────────────────────────────────────────────┤
│ C. STABILE SYSTEM-/DEVELOPER-INSTRUKTIONEN  │
│    Sicherheitsregeln, Agent-Rolle, Protocol  │
├──────────────────────────────────────────────┤
│ D. STABILER PROJEKT-/ARTEFAKT-KONTEXT       │
│    AGENTS.md / Ontologie / APIs / Policies   │
│    immutable Versionen + Hashes              │
├────── explicit cache breakpoint ─────────────┤
│ E. VERSIONIERTE THREAD STATE CAPSULE         │
│    Entscheidungen, Constraints, Referenzen   │
├────── optional second cache breakpoint ──────┤
│ F. APPEND-ONLY RECENT HISTORY                │
│    Messages, Tool Calls, Tool Results        │
├──────────────────────────────────────────────┤
│ G. VOLATILER TURN                            │
│    neue User-Message, Uhrzeit, Live-State    │
└──────────────────────────────────────────────┘
```

Dabei sollte B–D byte-/tokenmäßig möglichst deterministisch sein. Tooldefinitionen sollten nicht je Turn neu sortiert, mit wechselnden Beschreibungen versehen oder mit Laufzeit-IDs dekoriert werden. OpenAI nennt Änderungen von Toolnamen, Beschreibungen, Schemas oder Reihenfolge explizit als Prefix-relevant; Anthropic invalidiert bei Änderungen der Tooldefinitionen sogar Tool-, System- und Message-Caches. citeturn19view0turn18view0

Bei OpenAI ist es besser, eine stabile Toolmenge beizubehalten und sie über `tool_choice` beziehungsweise `allowed_tools` einzuschränken, statt Tools aus dem Prefix zu löschen und wieder hinzuzufügen; die aktuelle Doku empfiehlt genau dieses append-/stability-orientierte Vorgehen. citeturn19view3 Claude Code verfolgt dasselbe Effizienzziel auf Harness-Ebene mit bedarfsgeladenen MCP-Tooldefinitionen. citeturn21view1

User-ID, aktuelle Uhrzeit, zufällige Request-ID, Host-Telemetrie oder andere volatile Daten gehören dagegen **hinter** den statischen Cache-Breakpoint.

## Forks, Handoffs und Compaction: Replay, Summary oder Hybrid

### Warum weder Full Replay noch Summary allein ideal ist

Ein vollständiger Replay ist semantisch zunächst am sichersten: Er bewahrt alle ursprünglichen Nachrichten, Toolantworten und Nuancen. Er ist aber bei langen Threads teuer, kann Kontextgrenzen erreichen und garantiert nicht einmal, dass das Modell relevante alte Information zuverlässig nutzt. Die Studie *Lost in the Middle* fand bei mehreren Long-Context-Modellen deutlich schlechtere Leistung, wenn die relevante Information in der Mitte eines langen Kontextes lag statt am Anfang oder Ende. citeturn20search0turn20search4

Eine reine natürliche Zusammenfassung hat das umgekehrte Problem. Sie ist klein, aber nicht verlustfrei. Claude Code dokumentiert aus eigener Praxis explizit, dass bei Compaction detaillierte frühe Anweisungen verloren gehen können. citeturn21view1

Forschung zu Long-Context-Kompression zeigt zugleich, dass **selektive** Kompression nützlich sein kann: LongLLMLingua berichtete in seinen damaligen Benchmarks bei deutlich weniger Tokens sowohl Kosten- und Latenzvorteile als auch teilweise bessere Task-Performance; für etwa 10k-Token-Prompts wurden bei 2–6× Kompression 1,4–2,6× End-to-End-Latenzverbesserung berichtet. Das ist allerdings kein Beweis dafür, dass freie Conversation-Summaries immer korrekt sind; vielmehr spricht es dafür, irrelevante Masse gezielt zu entfernen und kritische Informationen zu schützen. citeturn20search3turn20search11

### Empfohlener Hybrid-Rebuild

Für jeden Compaction-Punkt sollte der Server deshalb eine versionierte **State Capsule** erzeugen:

```json
{
  "capsule_version": 7,
  "thread_id": "thr_123",
  "branch_id": "br_42",
  "covers": {
    "from_entry": "e000001",
    "through_entry": "e000381"
  },
  "source_log_hash": "sha256:...",
  "fork_ancestor": "e000244",

  "objective_summary": "...",

  "hard_constraints": [
    {"id": "C17", "text_verbatim": "...", "source_entry": "e000201"}
  ],

  "decisions": [
    {
      "id": "D31",
      "decision": "...",
      "status": "accepted",
      "source_entries": ["e000230", "e000235"]
    }
  ],

  "artifacts": [
    {
      "artifact_id": "architecture-spec",
      "version": "v14",
      "sha256": "...",
      "source_entry": "e000310"
    }
  ],

  "ontology_refs": [
    {
      "term": "ex:CustomerAccount",
      "ontology_version": "2026-09-14",
      "iri": "..."
    }
  ],

  "open_work": [...],
  "known_failures": [...],
  "recent_checkpoint": {...},

  "summary_model": "...",
  "summary_prompt_version": "...",
  "created_at": "..."
}
```

Der Rebuild einer kalten Session besteht dann aus vier Teilen:

**State Capsule + exakter Referenz-Ledger + jüngster unkomprimierter Tail + bedarfsgeladene ältere Historie.**

Das Modell bekommt nicht nur „Wir haben beschlossen X“, sondern maschinenlesbare Referenzen auf die ursprünglichen kanonischen Entries. Idealerweise besitzt es ein Read-only-Tool wie:

```text
thread.read_entries(thread_id, start_entry, end_entry)
thread.read_around(entry_id, before, after)
artifact.get(artifact_id, version | sha256)
artifact.resolve(reference)
```

Damit kann es bei Unsicherheit auf den Originaltext zurückgreifen, ohne dass 100.000 alte Tokens permanent im Prompt liegen.

### Was niemals nur zusammengefasst werden sollte

Folgende Daten würde ich **verbatim oder strukturiert exakt** erhalten:

| Exakt erhalten | Darf stark komprimiert werden |
|---|---|
| explizite User-Constraints und Akzeptanzkriterien | explorative Diskussionen |
| Dokument-/Artefakt-ID, Version und Content-Hash | lange Begründungen bereits verworfener Ansätze |
| Git-Commit, Branch, relevante Pfade und Symbolnamen | wiederholte Statusmeldungen |
| Ontologie-IRI, Namespace, Term-ID und Ontologieversion | verbose Build-/Compiler-Ausgabe ohne spätere Relevanz |
| API-/Schema-Versionen und wichtige Feldnamen | erfolgreiche repetitive Tool Calls |
| offene Fehler mit reproduzierbaren Inputs | große Dateiinhalte, sofern über Hash abrufbar |
| Permission-/Security-Entscheidungen | Recherche, deren Ergebnis als verifizierte Entscheidung persistiert ist |
| exakte numerische Werte, sofern später referenziert | allgemeine Konversation |
| Fork-Ancestor und Quell-Entry-IDs | bereits ersetzte Zwischenpläne |

Dies folgt direkt aus dem beobachteten Verlustproblem natürlicher Compaction sowie aus der Tatsache, dass sehr langer Kontext selbst nicht perfekt genutzt wird. citeturn21view1turn20search0

Lokale Artefakte würde ich **content-addressed** speichern:

```text
local_artifact_cache/
  sha256/<hash>            # immutable bytes
  manifests/<thread>/<id>  # logical name → exact hash/version
```

Der Thread speichert nur die kanonische Referenz und, falls ein Handoff zu einem anderen PC möglich sein muss, eine serverseitig erreichbare Quelle. Der lokale Cache ist dann reine Beschleunigung: Ist der Hash vorhanden, kein erneuter Download oder erneutes Tool-Reading; fehlt er, wird genau diese Version nachgeladen und gegen den Hash geprüft.

### Entscheidungsmatrix für Rebuilds

| Zustand | Strategie |
|---|---|
| Log seit Session-Erzeugung unverändert fortgeschrieben, gleiche Umgebung | Resume |
| Native Session weg, History klein | Full Replay akzeptabel |
| Fork am aktuellen nativen Session-Head | Native Fork, falls Capability zuverlässig |
| Fork an altem beliebigen Entry | neue Session + Capsule/Rebuild |
| Provider-/Modellwechsel | Hybrid-Rebuild; alten Prompt Cache als verloren betrachten |
| Rechnerwechsel | Hybrid-Rebuild + Artifact Cache warm-up |
| >~75 % Context | Compaction vorbereiten |
| >~90 % Context | aktiv compacten oder neue Session aus Capsule erzeugen |
| >95 % Context | keine große neue Turn-History mehr hinzufügen; Handoff/Rebuild bevorzugen |

Die letzten drei Grenzen entsprechen den expliziten ACP-Empfehlungen für `usage_update`. citeturn21view3

Ein wichtiges Detail: **Compaction sollte eine Epoch-Grenze sein.** Bis zur Grenze bleibt die Conversation append-only, was Provider-Caching maximiert. Dann wird einmal bewusst eine neue, kleinere Prefix-Struktur erzeugt. Anschließend bleibt wiederum diese neue Struktur stabil. Ständiges „leichtes Umschreiben“ alter Summaries pro Turn wäre für Prompt-Caching deutlich schlechter, weil OpenAI ausdrücklich warnt, dass Summarization/Compaction den Prefix und damit Cache-Reuse zurücksetzen kann. citeturn19view2

## Kosten-, Latenz- und Budgetsteuerung pro Thread

ACP-Telemetrie ist nützlich, aber nicht ausreichend. `usage_update` beschreibt laut Spezifikation **Session-Level-State**: verwendeten Kontext, Kontextgröße und optional kumulative Kosten. ACP trennt dies bewusst von noch detaillierter Per-Turn-Tokenabrechnung. Cached Tokens zählen dabei weiterhin vollständig zum Kontextfenster, auch wenn sie billiger verarbeitet werden. citeturn21view3

Darum sollte Ihr Server einen eigenen normalisierten Turn-Datensatz pflegen:

```text
TurnMetrics
  thread_id
  branch_id
  entry_head_before
  entry_head_after

  provider
  model
  harness
  agent_session_id
  session_action = reuse | resume | fork | rebuild | new
  capsule_version

  input_tokens_uncached
  cache_write_tokens
  cache_read_tokens
  output_tokens
  reasoning_tokens       # wenn verfügbar
  context_used
  context_limit

  provider_cost_actual
  normalized_cost_estimated
  pricing_snapshot_id
  currency

  session_start_ms
  session_resume_ms
  rebuild_ms
  prompt_build_ms
  provider_ttft_ms
  generation_ms
  tool_wait_ms
  total_turn_ms

  cache_hit_ratio
  artifact_cache_hits
  artifact_cache_misses
  compaction_count
  archive_fetch_count
```

Die Provider liefern dafür unterschiedliche Rohfelder. Anthropic exposes `cache_creation_input_tokens`, `cache_read_input_tokens` und reguläre `input_tokens`. citeturn18view0 OpenAI liefert unter `input_tokens_details` unter anderem `cached_tokens` und auf aktuellen Modellen `cache_write_tokens`. citeturn19view1 Gemini meldet Cache-Hits als `usage.total_cached_tokens`; auf der Enterprise-Plattform steht `cachedContentTokenCount` zur Verfügung. citeturn19view6turn19view7

Für Latenz sollte insbesondere **TTFT** separat von Gesamtlatenz gemessen werden. Prompt-Caching soll gerade die erneute Prefix-Verarbeitung vermeiden; Tool-Laufzeit oder lange Output-Generierung kann die Gesamtlatenz trotzdem dominieren. Anthropic beschreibt Prompt-Caching ausdrücklich als Kosten- und Processing-Time-Optimierung; Google nennt Kosten- und Latenzreduktion als Zweck seines Context Caching. citeturn18view0turn19view7

Ich würde vier Budgets serverseitig an den Thread hängen:

```text
ThreadBudget
  money:
    soft_limit
    hard_limit

  context:
    target_max_ratio     # z.B. 0.75
    forced_compact_ratio # z.B. 0.90

  turn:
    max_input_tokens
    max_output_tokens
    max_wall_time

  operations:
    max_tool_calls
    max_rebuild_tokens
    max_parallel_agents
```

Bei Forks sollte zusätzlich festgelegt werden, ob Kosten

1. einem gemeinsamen Thread-Pool,
2. einem Branch-Pool oder
3. beiden über ein Reservierungsmodell

zugerechnet werden. Für kollaborative Anwendungen ist ein **Parent-Budget mit Branch-Reservations** meist robuster, weil zehn billige Forks andernfalls gemeinsam das ursprünglich vorgesehene Thread-Budget sprengen können.

Provider- oder CLI-seitige Limits sollten nur eine zweite Schutzschicht sein. Der authoritative Budget Counter gehört auf den Server, genau wie das Log; andernfalls können Resume, Providerwechsel und Parallel-Forks die Rechnungsgrenzen des Orchestrators nicht konsistent abbilden.

Ein sinnvoller Cost-Governor könnte beispielsweise vor jedem Turn berechnen:

```text
projected_turn_cost =
  expected_uncached_input_cost
+ expected_cache_write_cost
+ expected_cache_read_cost
+ expected_output_cost
+ expected_tool_cost

if projected_total > hard_budget:
    reject / require explicit override
elif projected_total > soft_budget:
    compact, route cheaper model, or reduce context
```

Wichtig ist dabei ein versionierter **Pricing Snapshot**. Preise verändern sich; historische Thread-Kosten sollten deshalb niemals rückwirkend mit den heutigen Tarifen neu berechnet werden.

## Erwartbare Einsparungen

Die größten Einsparungen entstehen nicht aus „Session Resume“ allein, sondern aus der Kombination von:

**Session-Reuse → Prompt-Cache-Reuse → gelegentlicher strukturierter Compaction → Hybrid-Rebuild nur bei echten Fork-/Handoff-Grenzen.**

### Beispiel für einen stabilen Prefix

Nehmen wir einen Agent-Thread mit einem **20.000-Token-stabilen Prefix** aus Tools, Instruktionen und Projektkontext und 20 aufeinanderfolgenden Turns.

Ohne Prompt-Caching werden allein für diesen Prefix:

\[
20 \times 20{,}000 = 400{,}000
\]

Input-Tokens zum Normaltarif verarbeitet.

Bei **Claude Sonnet 5.5** kostet nach der aktuellen Anthropic-Tabelle ein 5-Minuten-Cache-Write 1,25× Basisinput und ein Cache-Hit nur 0,05×. citeturn18view0 Unter der vereinfachenden Annahme, dass Request 1 schreibt und die nächsten 19 Requests treffen:

\[
1.25 + 19 \times 0.05 = 2.20
\]

statt 20 Basiseinheiten.

Das entspricht **89 % geringeren Kosten auf genau diesem wiederverwendeten Prefix**.

Mit den aktuell dokumentierten Sonnet-5.5-Preisen von $2/M regulärer Input, $2,50/M 5-Minuten-Write und $0,10/M Hit ergibt sich für diese 20k × 20 Prefix-Tokens:

| Fall | Kosten nur für den 20k-Prefix |
|---|---:|
| 20× uncached | ca. **$0,80** |
| 1 Write + 19 Hits | ca. **$0,088** |
| Einsparung | ca. **89 %** |

Bei Anthropic 1-h-Caching kostet der initiale Write derzeit 2× Basisinput; dasselbe Szenario läge damit noch bei rund **85,3 % Prefix-Ersparnis**. citeturn18view0

Für aktuelle **OpenAI GPT-5.6+-Caching-Semantiken** beträgt der Cache-Write laut Doku 1,25× des uncached Input-Tarifs; Cache-Reads sind deutlich rabattiert. Zusammen mit append-only Conversation History ist die Größenordnung der Einsparung bei wiederholt identischem großem Prefix ebenfalls sehr hoch. OpenAI empfiehlt ausdrücklich, wachsende Conversation History zu erhalten, weil damit mehr als nur die ursprünglichen Instructions wiederverwendet werden können. citeturn19view2turn19view0

Bei **Gemini Enterprise** werden implizit gecachte Tokens aktuell mit 90 % Rabatt gegenüber normalem Input verrechnet. Ein vereinfachtes Szenario aus einem ersten normalen Prefix und 19 perfekten Hits entspricht:

\[
1 + 19 \times 0.1 = 2.9
\]

gegenüber 20 Basiseinheiten, also rund **85,5 % Ersparnis auf dem wiederverwendeten Prefix**. citeturn19view7

Diese Prozentwerte sind **nicht** gleich der gesamten API-Rechnung. Neue User-Nachrichten, neue Toolresultate, Output-Tokens und gegebenenfalls Reasoning bleiben zusätzlich. Ist beispielsweise 70 % des normalen Input-Spends tatsächlich ein wiederverwendbarer Prefix und spart dieser 84–89 %, ergibt sich näherungsweise:

\[
0.70 \times (0.84 \ldots 0.89)
\approx 59\% \ldots 62\%
\]

weniger **Input-Kosten insgesamt**, bevor zusätzliche Compaction-Effekte berücksichtigt werden.

### Beispiel für einen kalten Handoff

Angenommen, ein langer Thread hat am Handoff-Punkt 100k Tokens Replay-History.

Ein Full Replay sendet ungefähr:

```text
100k historische Tokens
+ aktuelle Turn-Tokens
```

Ein Hybrid-Rebuild könnte beispielsweise enthalten:

```text
10k State Capsule
 5k exakter Reference Ledger / Constraints
15k recent uncompressed tail
 5k aktuell benötigte Artefakt-Auszüge
----
35k Tokens
```

Das wären in diesem **illustrativen** Fall rund **65 % weniger Cold-Rebuild-Input**. Bei einer aggressiveren, gut strukturierten 20k-Capsule wären es rund 80 %. Die restliche History bleibt über Log-/Artifact-Tools exakt abrufbar und ist nicht verloren.

Die Forschung rechtfertigt, diese Richtung zu evaluieren, nicht blind vorauszusetzen: LongLLMLingua konnte bei spezifischen Long-Context-Benchmarks mit starker Kompression erhebliche Kosten- und Latenzreduktionen erzielen, während *Lost in the Middle* gleichzeitig zeigt, dass „einfach alles hineinstopfen“ kein Qualitätsoptimum garantiert. citeturn20search3turn20search0

Daher halte ich für ein gut cachebares Agent-Produkt folgende Zielgrößen für realistisch als **Engineering-Ziele, nicht SLA-Versprechen**:

| Metrik | Sinnvolles Ziel |
|---|---:|
| Cache-Hit-Quote auf statischem System-/Tool-Prefix | > 90 % bei laufenden Threads |
| Reduktion wiederverwendeter Prefix-Kosten | etwa 80–90 % providerabhängig |
| Gesamte Input-Kostenreduktion in langen linearen Threads | etwa 50–65 % bei hohem stabilen Anteil |
| Cold-Handoff-Rebuild gegenüber Full Replay | etwa 60–80 % weniger Input in gut komprimierbaren Threads |
| Full Replays nach erfolgreicher Initialisierung | Ausnahmefall |
| Summary-only-Rebuilds | praktisch 0 bei Threads mit exakten Referenzen |

## Konkrete Session-Policy und Quellenbasis

Die Policy, die ich implementieren würde, lässt sich auf eine kleine Zustandsmaschine reduzieren:

```text
                          ┌──────────────────┐
                          │ Canonical Thread │
                          │ append-only log  │
                          └────────┬─────────┘
                                   │
                            resolve next head
                                   │
                  ┌────────────────┴────────────────┐
                  │ compatible live session exists? │
                  └───────┬────────────────┬────────┘
                          │ yes            │ no
                          ▼                ▼
                       REUSE      resumable session exists?
                                             │
                                  ┌──────────┴───────────┐
                                  │ yes                  │ no
                                  ▼                      ▼
                                RESUME          native exact fork?
                                                        │
                                              ┌─────────┴─────────┐
                                              │ yes               │ no
                                              ▼                   ▼
                                          NATIVE FORK       REBUILD
                                                              │
                                            ┌─────────────────┴──────────────┐
                                            │ small history?                │
                                            ▼                               ▼
                                       FULL REPLAY                   HYBRID CAPSULE
                                                                      + recent tail
                                                                      + exact refs
                                                                      + retrieval
```

**Reuse** sollte nur erfolgen, wenn Head, Workspace, relevante Instruktionen, Toolschemas, Modell und andere semantisch relevante Einstellungen kompatibel sind.

**Resume** ist die bevorzugte ACP-Operation nach einem Prozess-Neustart, weil das stabile ACP-Verfahren gerade für die Wiederverbindung ohne Conversation-Replay eingeführt wurde. citeturn21view5 T3 Codes reale Implementierung bestätigt diese Priorität und bevorzugt Resume gegenüber Load, weil Load Tool-History replayt. fileciteturn2file11L157-L167

**Native Fork** ist eine Optimierung, keine Voraussetzung. Claude Code kann nativ zuverlässig eine bestehende Session kopieren. citeturn21view1 ACPs generischer Fork ist am 19. Oktober 2026 dagegen Draft und bietet noch keinen standardisierten beliebigen Message-Checkpoint-Fork. citeturn21view4 Deshalb muss Ihre eigene kanonische Fork-Logik unabhängig davon funktionieren.

**Compaction** sollte nur an bewussten Epoch-Grenzen stattfinden. Die ursprünglichen Log-Einträge bleiben unverändert. Neu hinzu kommen eine versionierte Capsule, exakte Source-Ranges und Hashes. Claude Codes eigenes Verhalten – zuerst Tooloutput entfernen, dann zusammenfassen und persistent wichtige Regeln separat halten – ist ein nützlicher Präzedenzfall. citeturn21view1turn21view2

**Prompt-Caching** sollte nicht als unsichtbare Magie behandelt werden, sondern als messbare Infrastruktur: Anthropic-`cache_read_input_tokens`, OpenAI-`cached_tokens`/`cache_write_tokens` und Gemini-`total_cached_tokens` gehören direkt in Ihre Turn-Telemetrie. citeturn18view0turn19view1turn19view6

Die wichtigste Primärquellenbasis für eine Implementierung ist damit:

- Das **Agent Client Protocol** für Resume-, Fork- und Usage-Semantik. Resume ist stabil, `usage_update` ist stabil, `session/fork` bleibt derzeit Draft. citeturn21view5turn21view3turn21view4
- **Anthropics Prompt-Caching-Dokumentation** für Prefix-Hierarchie, Breakpoints, 5-Minuten-/1-Stunden-TTL, Kosten und Invalidation. citeturn18view0
- **OpenAIs Prompt-Caching-Dokumentation** für gerenderten Prefix, append-only Conversation History, Cache-Lifetime, Breakpoints, Prewarming und maschinenlokales Routing. citeturn19view0turn19view1turn19view2turn19view3turn19view4
- **Googles Gemini-Dokumentation** für implizites Caching und die Enterprise-Caching-Eigenschaften. citeturn19view6turn19view7
- **Claude Code** für konkrete Resume/Fork-/Compaction-Semantik und Compaction-Hooks. citeturn21view1turn21view2
- **Codex** als Beispiel eines Harnesses, der Resume, Fork, Compaction und Rollout-Rekonstruktion als explizite Lifecycle-Konzepte behandelt. fileciteturn5file0L1-L12 fileciteturn5file7L125-L136 fileciteturn5file11L196-L207
- **OpenCode** als Beispiel für automatische Compaction, Fork-Sessions und ACP-Integration. citeturn15search0 fileciteturn8file6L121-L132 fileciteturn8file10L220-L230
- **T3 Code** als besonders relevantes Orchestrierungsbeispiel, das Resume gegenüber Load bereits bewusst priorisiert. fileciteturn2file11L157-L167
- *Lost in the Middle* und *LongLLMLingua* als Evidenz dafür, dass weder unbegrenzt langer Rohkontext noch unstrukturierte Kompression optimal sind. citeturn20search0turn20search3

Die daraus resultierende Architektur lässt sich in einem Satz zusammenfassen:

> **Log first, session second, cache third:** Der Server besitzt Geschichte und Branch-Semantik; Agent-Sessions beschleunigen den häufigen linearen Pfad; Provider-Prompt-Caches beschleunigen wiederum die Sessions. Forks und Handoffs dürfen jederzeit aus dem Log über eine versionierte Hybrid-Capsule reproduzierbar sein, ohne von irgendeiner dieser beiden Cache-Schichten abhängig zu werden.
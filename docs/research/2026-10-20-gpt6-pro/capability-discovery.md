# LLM-Provider- und Modellfähigkeiten ohne hartcodiertes Modellwissen entdecken

## Kernergebnis und Architekturprinzip

Die wichtigste Schlussfolgerung der Recherche ist: **Es gibt heute keinen universellen, providerübergreifenden Model-Capability-Endpunkt, und „OpenAI-kompatibel“ löst dieses Problem nicht.** Die offiziellen Modelllisten reichen von sehr spartanisch bis erstaunlich reichhaltig. OpenAIs `GET /v1/models` liefert im Wesentlichen Identität, Besitzer, Erstellungs- und Abschaltdatum; Anthropics `GET /v1/models` liefert inzwischen dagegen Kontextlimits, Lifecycle und einen strukturierten `capabilities`-Block; Gemini liefert Tokenlimits, unterstützte Generation-Methoden und sogar ein `thinking`-Flag; Ollama verteilt relevante Informationen auf `/api/tags` und `/api/show`. citeturn20view0turn14view0turn14view3turn20view1

Daraus folgt für eine Anwendung mit einem Horizont von ungefähr fünf Jahren: **Nicht Modellwissen hardcoden, sondern eine versionierte Discovery- und Evidence-Schicht bauen.** Ein Adapter darf wissen, *wie* ein Provider `GET /models`, `models.list`, `/api/show` oder einen ACP-Handshake spricht; er sollte aber nicht wissen, dass etwa Modell `foo-2026-x` Vision oder 1 Mio. Tokens unterstützt. Selbst Anthropic warnt bei seinem neu eingeführten `line`-Feld ausdrücklich davor, eine Modellfamilie aus der Modell-ID abzuleiten. citeturn14view0

Noch wichtiger ist die Trennung der Ebenen. Eine Capability kann gelten für:

1. das **abstrakte Modell**,
2. die **Provider-Implementierung dieses Modells**,
3. einen konkreten **Endpoint/Deployment/Account/Region**,
4. einen **API-Modus** wie Responses vs. Chat,
5. oder einen **Agent-Harness** wie Claude Code/Codex über ACP.

Diese Ebenen dürfen nicht miteinander verschmolzen werden. OpenRouter dokumentiert beispielsweise ausdrücklich ein provider-spezifisches `context_length` im `top_provider`-Objekt; Models.dev hat aus demselben Grund inzwischen getrennte kanonische Model-Metadaten und Provider-Overrides. citeturn19view0turn19view2

**Empfohlene Grundarchitektur:**

> **Live Discovery → provider-spezifische Enrichment-Adapter → externe Registries → Cache → gezielte Probes → explizite Overrides → immutable Capability Snapshot**

Dabei sollte `unknown` eine vollwertige Antwort sein. Eine fehlende Angabe darf **niemals automatisch `false`** bedeuten. Der Resolver sollte mindestens zwischen `supported`, `unsupported`, `conditional`, `unknown` und optional `conflicted` unterscheiden. Gerade Community-Registries zeigen, wie gefährlich die Gleichsetzung „kein Flag = false“ sein kann: LiteLLM pflegt Modellfähigkeiten in einer externen Map; ein eigener Incident Report von 2026 dokumentiert, dass ein fehlerhafter Commit temporär zum Rückfall auf eine veraltete lokale Kopie führte. citeturn19view3turn19view4

Meine konkrete Empfehlung wäre deshalb:

**Models.dev als primäre offene Bootstrap-Registry, LiteLLM als zweite unabhängige Registry, OpenRouter als sehr wertvolle endpoint-/broker-spezifische Quelle und die echten Provider-/Agent-Endpunkte immer als höherwertige Live-Evidence.** Keine dieser Registries sollte alleinige Wahrheit sein. citeturn19view2turn19view3turn19view0


## Was Provider und Agent-Protokolle heute tatsächlich melden

### Vergleich der offiziellen Discovery-Oberflächen

| Provider / Protokoll | Discovery | Automatisch verfügbare relevante Felder | Was weiterhin fehlt oder missverständlich ist |
|---|---|---|---|
| **OpenAI** | `GET /v1/models` | `id`, `created`, `owned_by`, `object`, inzwischen `shutdown_date` | Kein Context Window, keine Modalitäten, kein Reasoning-Flag, keine Tools, kein Structured Output, keine Preise im List-Endpunkt. Diese Informationen stehen separat im Modellkatalog bzw. Feature-Dokumentationen. citeturn20view0turn22search11 |
| **Anthropic** | `GET /v1/models` | `id`, `display_name`, `created_at`, Lifecycle, Deprecation/Retirement, `line`, `max_input_tokens`, `max_tokens` sowie strukturierter `capabilities`-Block | Sehr gut, aber selbst hier ist nicht jede Semantik abgedeckt; insbesondere ist `server_tools` nicht dasselbe wie beliebiges clientseitiges Function Calling. Preise sind nicht Teil dieses Objekts. citeturn14view0 |
| **Google Gemini API** | `GET /v1beta/models`, `models.get` | `name`, `baseModelId`, `version`, `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods`, `thinking`, Sampling-Grenzen und Defaults | Keine vollständige Tool-/Structured-Output-/Modalitätsmatrix und keine Preise in diesem Resource-Typ. citeturn14view3 |
| **Ollama** | `GET /api/tags`; zusätzlich `POST /api/show` | Tags liefert Modellname, Digest, Größe, Format, Familie, Parametergröße, Quantisierung. `/api/show` liefert u. a. `model_info`, Architekturmetadaten, das GGUF-Context-Limit und ein `capabilities`-Array. | Informationen sind auf mehrere Endpunkte verteilt; Capability-Semantik ist Ollama-spezifisch. Preise sind für lokale Inferenz naturgemäß kein API-Modellpreis. citeturn20view1 |
| **GWDG/KISSKI SAIA / Academic Cloud** | OpenAI-kompatibles `/v1/models` | Offiziell als OpenAI-kompatibel dokumentiert; die Dokumentation führt zusätzlich eine laufend aktualisierte Modell-/Modalitätstabelle. | Der dokumentierte `/models`-Contract verspricht keine reiche Capability-Struktur. Reasoning wird bei einzelnen Modellen separat dokumentiert. Deshalb `/models` primär für Verfügbarkeit verwenden. citeturn20view2turn22search3 |
| **Generischer „OpenAI-compatible“-Host** | meist `/v1/models` | Sicher angenommen werden sollte nur der minimale OpenAI-artige Basiskontrakt; Erweiterungen müssen dynamisch geparst werden. | „OpenAI-compatible“ ist **kein** Capability-Metadatenstandard. Insbesondere Context Window, Tooling, Vision oder JSON Schema dürfen nicht daraus inferiert werden. Das folgt bereits aus dem sehr knappen OpenAI-Contract und Implementierungen wie SAIA. citeturn20view0turn20view2 |
| **ACP** | `initialize`, danach Session-Konfiguration | Agent-Version, Prompt-Unterstützung für Image/Audio/Embedded Context, MCP-Transporte; Session Config kann semantisch als `model`, `model_config` oder `thought_level` kategorisierte Optionen liefern. | Kein standardisiertes Context Window, Pricing oder vollständiger LLM-Capability-Datensatz. ACP beschreibt den **Agenten**, nicht dessen zugrunde liegendes Modell. citeturn21view0turn21view1turn21view2 |
| **MCP** | Initialize/Capabilities, danach z. B. `tools/list` | Ein Server kann `tools` deklarieren und die verfügbaren Tools mitsamt ihren Schemas dynamisch auflisten. | MCP ist kein Modellregister. Im Spec-Release 2026-07-28 wurde Sampling sogar deprecated; die empfohlene Migration ist direkte Integration mit LLM-Provider-APIs. citeturn14view2turn21view4 |

### OpenAI: `/models` ist absichtlich nur ein Inventar

Der aktuelle OpenAI-Endpunkt beschreibt sich als Liste der verfügbaren Modelle mit grundlegenden Informationen. Der konkrete `Model`-Typ enthält `id`, `created`, `object`, `owned_by` und `shutdown_date`. Context Window, Reasoning, Input-Modalitäten und Pricing fehlen. Gleichzeitig führt der separate aktuelle Modellkatalog Context Window, Max Output, Reasoning-Stufen und Preise auf. Das bedeutet architektonisch: **Der `/models`-Endpoint kann Verfügbarkeit beweisen, aber nicht Eignung für einen Workflow.** citeturn20view0turn22search11

Für OpenAI-kompatible Drittanbieter sollte man deshalb noch konservativer sein. Ein Drittanbieter darf zusätzliche Felder zurückliefern; ein permissiver Parser sollte sie erfassen. Fehlen sie jedoch, ist das Ergebnis `unknown`, nicht eine aus der Modell-ID abgeleitete Capability.

### Anthropic ist derzeit das beste Beispiel für native Capability Discovery

Anthropics aktueller Model-Contract ist deutlich weiter. Neben Lifecycle und Tokenlimits gibt es einen `capabilities`-Block, dessen bekannte Schlüssel laut API vollständig vorhanden sind. Das aktuelle Schema umfasst unter anderem Batch, Citations, Code Execution, Context Management, `effort`, Image/PDF Input, Server Tools, Structured Outputs und Thinking. `thinking` kann sogar Typen wie `adaptive`, `enabled` und `disabled` unterscheiden; `effort` hat modellabhängige Stufen. citeturn14view0

Das ist ein gutes Vorbild für das eigene interne Schema, aber kein Grund, Anthropics Begriffe eins zu eins zum Universalstandard zu erklären. Beispielsweise beschreibt:

```text
capabilities.server_tools.web_search.supported
```

einen providerseitigen Server-Tool-Pfad. Das ist semantisch etwas anderes als:

```text
model accepts arbitrary client-defined JSON-schema tools
```

Genau solche Unterschiede sollte das Normalisierungsschema erhalten statt sie in ein einziges `tools: true` zu pressen. citeturn14view0

### Gemini liefert nützliche Limits und ein Reasoning-Signal

Geminis `models.list`/`models.get` sind ebenfalls deutlich informativer als OpenAIs Modellliste. Sie enthalten `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods` und inzwischen `thinking: boolean`, außerdem erlaubte bzw. voreingestellte Samplingparameter. citeturn14view3

Das zeigt gleichzeitig, warum ein eigenes Schema nicht nur ein Feld `context_window` haben sollte: Google veröffentlicht getrennte **Input- und Output-Limits**, während OpenRouter beispielsweise ausdrücklich darauf hinweist, dass bei seinen Modellen Input und Output denselben Context Window teilen und das maximale Completion-Limit nur eine zusätzliche Obergrenze ist. citeturn14view3turn19view0

Ein universelles Modell sollte deshalb mindestens unterscheiden:

```text
max_input_tokens
max_output_tokens
max_combined_context_tokens
context_semantics
```

und unbekannte Werte getrennt lassen.

### Ollama eignet sich gut für lokale Runtime Discovery

Ollamas `/api/tags` ist eher Inventar- und Artefaktmetadaten: Digest, Größe, GGUF-Format, Modellfamilie, Parametergröße und Quantisierung. `/api/show` ist für Capability Discovery wesentlich wertvoller: dort kann man Modellmetadaten wie `<architecture>.context_length` und ein `capabilities`-Array erhalten. citeturn20view1

Für lokale Modelle ist zusätzlich wichtig, nicht „Modell“ und „Deployment“ zu vermischen. Quantisierung, Template, Modelfile und lokale Runtime-Konfiguration sind Eigenschaften der installierten Variante. Zwei Installationen derselben nominellen Modellfamilie können daher andere praktische Limits oder Features haben. Ollama macht diese Deployment-Ebene mit Digest, Quantisierung und Modellinformationen explizit sichtbar. citeturn20view1

### KISSKI/Academic Cloud ist ein gutes Beispiel für die Grenzen von Kompatibilität

GWDG dokumentiert SAIA explizit als OpenAI-kompatible API und bietet `/chat/completions`, `/completions`, `/embeddings`, `/models` und weitere Endpunkte an. Eine aktuelle Dokumentationsseite listet zusätzlich Modalitäten wie Text oder Image und führt für Modelle auch Context Windows und Empfehlungen. Die Dokumentation sagt außerdem, dass die Modellpalette regelmäßig aktualisiert wird. citeturn20view2turn22search3

Für Ihre Anwendung sollte daraus aber **nicht** folgen, die HTML-Tabelle zur primären Machine-Readable Registry zu machen. Besser ist:

`/models` → credential-spezifische Verfügbarkeit,

externe Registry / gecachte offizielle Metadaten → Limits und Features,

Probes bzw. Override → Lücken,

und optional ein GWDG-spezifischer Enricher, falls künftig ein strukturierter Capability-Endpunkt hinzukommt.

### ACP und MCP müssen als andere Ebene modelliert werden

ACP kann beim `initialize`-Handshake explizit sagen, ob der Agent Image-, Audio- oder Embedded-Resource-Prompts akzeptiert und ob er sich über HTTP bzw. das inzwischen veraltete SSE-Verfahren mit MCP-Servern verbinden kann. Die Session-Konfiguration kann außerdem dynamische Auswahlfelder bereitstellen und diese semantisch als `model`, `model_config`, `thought_level` usw. kategorisieren. Die ACP-Spezifikation sagt ausdrücklich, dass Clients unbekannte Kategorien robust behandeln müssen. citeturn21view0turn21view1turn21view2

Das ist für Claude Code/Codex-artige Agenten sehr nützlich: Sie können beispielsweise erfahren,

```text
Agent accepts image prompts
Agent can connect to MCP over HTTP
Agent exposes selectable model X/Y/Z
Agent exposes thought level low/medium/high
```

aber **nicht** automatisch:

```text
Model X has 200k context
Model X guarantees JSON Schema
Model X costs $N
```

ACP sollte daher als **agent capability source** gespeichert werden, nicht als Modellregistry. citeturn21view0turn21view3

Bei MCP ist die Trennung noch klarer. Ein MCP-Server mit `tools`-Capability muss `tools/list` bedienen, sodass Ihre Anwendung dynamisch herausfinden kann, *welche externen Aktionen* verfügbar sind und welche Input-Schemas sie besitzen. Das sagt aber noch nichts darüber aus, ob das zugrunde liegende Modell native Function Calls erzeugt oder ein Agent-Harness Tool Calls anderweitig emuliert. citeturn14view2

Die aktuelle MCP-Spezifikation von Juli 2026 verstärkt diese Trennung: Sampling, Roots und Logging wurden deprecated; für Sampling empfiehlt der Standard ausdrücklich den Wechsel zu direkten LLM-Provider-APIs. MCP sollte also **nicht** zu einer langfristigen Modell-Discovery-Schicht gemacht werden. citeturn21view4


## Externe Registries und ihre Vertrauensgrenzen

### Vergleich der sinnvollsten Quellen

| Registry | Besonders wertvolle Daten | Aktualisierung | Lizenz / Nutzbarkeit | Einschätzung |
|---|---|---|---|---|
| **Models.dev** | Kanonisches Modell vs. Provider-Deployment getrennt; Reasoning, Tool Call, Structured Output, Modalitäten, Limits, Open Weights, Lizenz, Knowledge Date; providerseitige Kosten und Overrides | Community-gepflegte TOML-Dateien; Website/API werden daraus generiert. Deployment-Workflow läuft bei Pushes auf den Entwicklungsbranch. | Repository ist MIT-lizenziert. citeturn19view2turn17search16 | **Beste allgemeine Bootstrap-Quelle** für Ihr Problem |
| **LiteLLM Model Cost Map** | Input/Output-Limits, viele Preisdimensionen, Regionen, Vision, Audio, Function Calling, Parallel Calls, Reasoning, Response Schema, Prompt Caching, Web Search usw. | PR-basiert; LiteLLM kann die Map direkt von GitHub `main` laden und hält eine lokale Fallback-Kopie. citeturn19view3turn19view4 | LiteLLM-Repository wird als MIT-lizenziert ausgewiesen. citeturn19view4 | **Sehr guter unabhängiger Zweit-Feed**, aber nicht als alleinige Wahrheit |
| **OpenRouter Models API** | Context, Architektur/Modalitäten, Pricing, providerbezogene Limits sowie `supported_parameters` einschließlich `tools`, `reasoning`, `include_reasoning`, `structured_outputs`, `response_format` | Operativer Live-Katalog des Brokers; keine in den recherchierten Unterlagen erkennbare feste Freshness-SLA | Hosted Service; ich würde ohne separate rechtliche Prüfung **nicht** von einer offenen Datenlizenz wie MIT/CC ausgehen. | **Sehr stark für OpenRouter selbst**, als Drittquelle für andere Provider nur nachrangig |

Models.dev ist architektonisch besonders interessant, weil es genau die Trennung vorgenommen hat, die auch Ihre Anwendung benötigt. Modell-unabhängige Fakten liegen in `models/...`, providerbezogene Details in `providers/...`; ein Provider kann über `base_model` erben und anschließend Context, Output-Limit, Modalitäten, Features oder Preis überschreiben. Die generierte API liefert dafür `canonical_model_id`, sodass der Consumer nicht aus Namen raten muss. citeturn19view2

Die modellglobalen Models.dev-Felder umfassen ausdrücklich unter anderem `attachment`, `reasoning`, `tool_call`, `structured_output`, `temperature`, Limits, Modalitäten, Open-Weights-Status und Lizenz. Genau das macht Models.dev erheblich geeigneter als einen simplen Preisfeed. Das Projekt bezeichnet sich allerdings selbst als community-contributed und bittet Nutzer ausdrücklich um Hilfe, die Daten aktuell zu halten. Daher sollte „Models.dev sagt true“ gute Registry-Evidence sein, aber nicht denselben Rang haben wie der konkrete Provider-Endpunkt oder ein erfolgreicher Endpoint-spezifischer Probe. citeturn19view2

LiteLLMs `model_prices_and_context_window.json` ist komplementär sehr wertvoll. Die aktuelle dokumentierte Sample-Spec enthält unter anderem `max_input_tokens`, `max_output_tokens`, `input_cost_per_token`, `output_cost_per_token`, Reasoning-Token-Kosten, `supports_function_calling`, `supports_parallel_function_calling`, `supports_reasoning`, `supports_response_schema`, `supports_vision`, Audio, Prompt Caching, Web Search und Regionen. Neue Preisdimensionen wurden im Laufe der Zeit hinzugefügt; deshalb ist die Datei eine gute Quelle gerade für Cost Accounting. citeturn19view3

Der LiteLLM-Incident vom Januar 2026 ist zugleich ein hervorragendes Argument für Ihre geplante Architektur: ein syntaktisch kaputter Registry-Commit führte etwa 20 Minuten lang zum Rückfall auf eine veraltete lokale Kopie; neuere Modelle hatten dadurch keine korrekte Kostenauflösung. LiteLLM hat danach CI-Validierung, Warnungen und Integritätsprüfungen hinzugefügt. Das zeigt, warum ein Produktionssystem Registry-Versionen, Response Hashes und Staleness explizit speichern sollte. citeturn19view4

OpenRouter ist besonders interessant, weil dessen `supported_parameters` bereits eine Art maschinenlesbarer Capability-Sprache bildet. Die aktuelle Dokumentation nennt beispielsweise `tools`, `tool_choice`, `reasoning`, `include_reasoning`, `structured_outputs` und `response_format`; außerdem publiziert die API providerbezogene Context- und Completion-Limits. citeturn19view0

Man sollte diese Daten aber richtig interpretieren: `supported_parameters` beschreibt **die über OpenRouter erreichbare, normalisierte API-Oberfläche**, nicht zwangsläufig eine unveränderliche intrinsische Eigenschaft des Basismodells. Für einen Benutzer, der dasselbe Modell direkt bei Anthropic, Gemini, einem Academic-Cloud-Host oder lokal verwendet, kann die Capability anders aussehen. Das ist eine direkte Konsequenz der von OpenRouter dokumentierten providerbezogenen Limits und der von Models.dev separat modellierten Provider Overrides. citeturn19view0turn19view2

### Empfohlene Vertrauensordnung

Ich würde **keine einzige feste globale Source-Priority** verwenden. Die Priorität sollte vom Feld und Scope abhängen:

| Information | Bevorzugte Evidence |
|---|---|
| „Ist dieses Modell für diesen API-Key auswählbar?“ | Live Model List des konkreten Endpoints |
| „Kann dieser konkrete Endpoint Feature X?“ | Erfolgreiche endpoint-spezifische Capability-Metadaten oder Probe |
| „Was ist das Context Limit dieses Deployments?“ | Provider API → provider-spezifische Registry → Override |
| „Was kann das abstrakte Basismodell?“ | Offizielle Model-Metadaten → Models.dev canonical model |
| „Wie viel kostet genau dieser Providerpfad?“ | Provider/Broker-Preisquelle → Registry; nie abstrakter Modellpreis |
| „Kann der Agent Image/MCP/Thought-Level?“ | ACP-Handshake/Session Config |
| „Welche MCP-Tools existieren gerade?“ | MCP `tools/list` |
| „Welche Skills besitzt dieser Agent?“ | agent-spezifische Discovery/Extension oder Override; sonst `unknown` |

Diese feldbezogene Resolution ist wesentlich robuster als „Provider schlägt Registry“ oder „Registry A schlägt Registry B“ als universelle Regel.


## Vorgeschlagenes Capability-Schema

Der wichtigste Schema-Entscheid ist, **Wert, Scope und Evidence getrennt zu modellieren**. Ein bloßes

```json
{
  "supports_tools": true
}
```

ist langfristig nicht ausreichend.

Eine praktikable, erweiterbare Form wäre beispielsweise:

```yaml
schema_version: "1.0"

subject:
  endpoint_id: "ep_..."
  provider_adapter: "anthropic"
  provider_adapter_version: "3.2.0"

  # Immer opaque behandeln. Nicht aus dem Namen ableiten.
  model_id: "..."
  canonical_model_id: null

  deployment:
    region: null
    account_scope_hash: "..."
    api_variant: "messages"

availability:
  listed:
    state: supported
    evidence: ["ev_model_list_..."]

  callable:
    state: unknown
    evidence: []

lifecycle:
  state: active
  deprecation_at: null
  retirement_at: null

io:
  input:
    text:  { state: supported }
    image: { state: unknown }
    audio: { state: unknown }
    video: { state: unknown }
    pdf:   { state: unknown }

  output:
    text:  { state: supported }
    image: { state: unknown }
    audio: { state: unknown }

limits:
  max_input_tokens:
    value: 200000
    state: supported
    semantics: "provider_declared_input_limit"

  max_output_tokens:
    value: 32000
    state: supported

  max_combined_context_tokens:
    value: null
    state: unknown

reasoning:
  availability:
    state: supported

  control:
    kinds: ["effort_levels"]
    values: ["low", "medium", "high"]
    state: supported

  trace:
    visibility: unknown
    forms: []

tools:
  client_defined_calls:
    state: unknown

  parallel_calls:
    state: unknown

  tool_choice:
    state: unknown

  strict_argument_schema:
    state: unknown

  provider_managed:
    web_search: { state: supported }
    code_execution: { state: supported }

structured_output:
  json_syntax:
    state: unknown

  json_schema:
    state: supported
    guarantee: unknown
    dialect: null

  strict_schema_enforcement:
    state: unknown

agent:
  protocol: null

  prompt:
    image: { state: unknown }
    audio: { state: unknown }

  mcp_client:
    http: { state: unknown }

  skills:
    state: unknown
    advertised: []

pricing:
  state: unknown
  currency: null

  meters: []
  # Beispiel:
  # - meter: input_token
  #   unit: 1000000
  #   price: 3.00
  #   conditions: {}
  #
  # - meter: cache_read_token
  # - meter: reasoning_output_token
  # - meter: web_search_request
  # - meter: image_output

evidence:
  - id: "ev_model_list_..."
    source_type: provider_api
    scope: endpoint_model
    source_revision: null
    response_sha256: "..."
    observed_at: "2026-10-19T..."
    expires_at: null
    status: fresh

resolution:
  resolver_version: "2.4.1"
  override_revision: "..."
  probe_suite_version: "1.7.0"

  capability_fingerprint: "sha256:..."
  snapshot_id: "sha256:..."
  resolved_at: "2026-10-19T..."
```

### Capability-Werte sollten mehr als Boolean sein

Ich würde überall dieselbe kleine Algebra verwenden:

```text
supported
unsupported
conditional
unknown
conflicted
```

`unsupported` darf nur gesetzt werden, wenn es tatsächlich negative Evidence gibt. **Abwesendes Feld → `unknown`.**

`conditional` sollte Maschinenbedingungen mitführen können:

```yaml
state: conditional
conditions:
  endpoint: responses
  reasoning_effort: ["medium", "high"]
  region: ["eu"]
  max_schema_depth: 5
```

`conflicted` ist sinnvoll, wenn zwei ungefähr gleichwertige Quellen für denselben Scope widersprechen und keine klare höhere Evidence existiert. Der Resolver kann dann streng bleiben statt willkürlich die zuletzt geladene Registry zu nehmen.

### Scope ist genauso wichtig wie Value

Für jeden Claim sollte mindestens einer dieser Scopes möglich sein:

```text
canonical_model
provider_model
endpoint
deployment
account
api_operation
agent
session
```

Das verhindert typische Fehler wie:

> Models.dev sagt, Modell X habe 1M Kontext → also hat meine quantisierte lokale Ollama-Variante ebenfalls 1M.

oder:

> OpenRouter unterstützt `tools` → also unterstützt derselbe Modellname auf einem akademischen vLLM-Host ebenfalls Tools.

Beides ist nicht sicher. Models.dev hat aus genau diesem Grund providerseitige Overrides eingeführt; Ollama exposeiert deploymentbezogene Artefakt- und Architekturinformationen. citeturn19view2turn20view1

### Preise als extensible Meter statt feste Spalten

Ein festes Schema mit nur

```text
input_price
output_price
```

wird keine fünf Jahre überleben. LiteLLM kennt bereits heute zusätzliche Meter für Audio, Reasoning Tokens, File Search, Vector Storage, Web Search, Computer Use und andere Dimensionen. OpenRouter weist außerdem darauf hin, dass neue Pricing-Conditions hinzukommen können und unbekannte Conditions nicht blind angewendet werden sollen. citeturn19view3turn19view0

Deshalb:

```yaml
pricing:
  meters:
    - meter: input_token
      unit: 1000000
      currency: USD
      price: 1.25
      conditions:
        region: global

    - meter: cache_read_token
      unit: 1000000
      currency: USD
      price: 0.125
      conditions: {}
```

Unbekannter Meter oder unbekannte Condition → Kosten für diesen Pfad `unknown`, **nicht null oder kostenlos**.


## Discovery-, Cache-, Override- und Probe-Pipeline

### Discovery zuerst endpoint-spezifisch

Ein neues Endpoint-Profil sollte ungefähr diese Kette durchlaufen:

```text
normalize endpoint
      │
      ▼
identify adapter / protocol
      │
      ├──► live model inventory
      │
      ├──► provider-specific model metadata
      │
      ├──► ACP initialize/session config, falls Agent
      │
      └──► runtime metadata, z. B. Ollama /api/show
      │
      ▼
normalize claims
      │
      ▼
join external registries
      │
      ▼
load last-known-good cache
      │
      ▼
detect unresolved required capabilities
      │
      ▼
optional cheap probes
      │
      ▼
apply user/project overrides
      │
      ▼
resolve + freeze CapabilitySnapshot
```

Der Provideradapter sollte **Schemawissen, aber kein Modellwissen** enthalten. Für Anthropic darf er also wissen:

```text
capabilities.thinking.supported
    → reasoning.availability
```

und für Gemini:

```text
thinking
    → reasoning.availability
```

aber nicht:

```text
if model_id startsWith "claude-opus" then reasoning=true
```

Anthropic liefert inzwischen sogar explizit `line` und warnt davor, diese aus der ID abzuleiten; das ist eine starke Bestätigung für diesen Ansatz. citeturn14view0

### Opaque IDs statt Namensheuristiken

Modell-IDs sollten grundsätzlich opaque sein. Canonicalisierung darf nur über explizite Beziehungen erfolgen, beispielsweise Models.devs `canonical_model_id`, nicht über Regexes wie:

```text
"claude*" → anthropic
"gpt*"    → openai
"gemini*" → google
```

Models.dev trennt explizit kanonisches Modell und providerseitige IDs und veröffentlicht dafür die kanonische Zuordnung maschinenlesbar. citeturn19view2

Bei einem unbekannten OpenAI-kompatiblen Endpoint ist daher:

```yaml
provider_model_id: "foo-v7-fast"
canonical_model_id: null
```

vollkommen korrekt.

### Cache als Evidence Store, nicht als Wahrheit

Speichern Sie nicht nur den zuletzt aufgelösten Wert, sondern die **einzelnen Claims**:

```yaml
claims:
  - field: limits.max_input_tokens
    value: 200000
    scope: endpoint_model
    source: provider_api
    observed_at: ...

  - field: limits.max_input_tokens
    value: 180000
    scope: provider_model
    source: models_dev
    source_revision: abc123
    observed_at: ...

  - field: limits.max_input_tokens
    value: 200000
    scope: endpoint_model
    source: project_override
    revision: 41
```

Dann lässt sich später nachvollziehen, warum der Resolver einen Wert gewählt hat.

Das LiteLLM-Ereignis von 2026 zeigt konkret, warum „latest registry JSON“ nicht ausreichend ist: die Remote-Map war kurzzeitig ungültig und LiteLLM verwendete eine ältere lokale Kopie. Eine last-known-good Strategie ist deshalb sinnvoll, aber Staleness muss sichtbar bleiben. citeturn19view4

Ein guter Cache-Key wäre etwa:

```text
provider-adapter
+ normalized endpoint origin/base path
+ API version
+ region/deployment
+ hashed account/tenant scope
+ opaque model ID
```

**Keine API-Keys in Hash oder Snapshot aufnehmen.**

Unterschiedliche Konten sollten getrennt werden, weil Modellverfügbarkeit und Features accountabhängig sein können.

### Overrides als deklarative Claims

Overrides sollten nicht einen separaten „Hack“-Codepfad bilden, sondern dieselbe Claim-Struktur verwenden:

```yaml
overrides:
  - match:
      endpoint: "academiccloud-prod"
      model: "my-model"

    capabilities:
      limits.max_input_tokens: 131072
      tools.client_defined_calls:
        state: supported

    reason: "Verified against institutional deployment"
```

Sinnvolle Spezifität:

```text
project override
    >
user override
    >
deployment-specific observed/probed fact
    >
official live provider metadata
    >
provider-specific registry record
    >
canonical-model registry record
    >
heuristic
```

Dabei würde ich **Heuristiken standardmäßig deaktivieren** oder höchstens als `unknown`-anreichernde Hinweise verwenden.

Für `availability` ist eine leicht andere Semantik sinnvoll. Ein Modell kann beispielsweise nicht gelistet, aber trotzdem direkt aufrufbar sein. Modellieren Sie daher lieber:

```text
listed
callable
unlisted_callable
access_denied
unknown
```

statt eines einzigen `available: true/false`.

### Probing nur zur Auflösung konkreter Unknowns

Probes sollten keine zweite Benchmark-Suite werden. Sie sollten billig, deterministisch, datensparsam und Capability-spezifisch sein.

**Tool Calling.** Senden Sie genau ein harmloses, eindeutig benanntes Test-Tool mit kleinem JSON-Schema und eine Instruktion, dieses aufzurufen.

Ergebnisinterpretation:

```text
API rejects tools parameter as unsupported
    → strong endpoint-scoped negative evidence

API accepts and emits structured tool call
    → positive evidence

API accepts tools but answers in text
    → still unknown / behavioral failure
       NOT "unsupported"
```

Ein Modell kann einen Tool Call trotz technischer Fähigkeit einfach nicht wählen. OpenRouter unterscheidet deshalb sinnvoll zwischen Parameterunterstützung wie `tools` und `tool_choice`. citeturn19view0

**Structured Output.** Hier sollten zwei Dinge getrennt geprobt werden:

```text
Does the API accept the schema mechanism?
Does the returned value conform to the schema?
```

Ein einziges korrektes JSON beweist keine serverseitige Constraint-Garantie. LiteLLM dokumentiert selbst, dass nicht alle Modelle JSON Schema nativ unterstützen und dass LiteLLM alternativ clientseitige Schema-Validierung durchführen kann. Das zeigt, warum `response_schema=true` und „provider guarantees constrained decoding“ nicht dieselbe Behauptung sind. citeturn15search1

**Image Input.** Eine kleine, nicht personenbezogene Testgrafik plus eine einfache Frage kann positive Vision-Evidence liefern. Ein Unsupported-Media-/Request-Fehler liefert endpointbezogene negative Evidence. Format- und Größenlimits sollten separat gespeichert werden.

**Reasoning.** Reasoning sollte **niemals aus der sprachlichen Qualität oder Länge einer Antwort inferiert werden**. Ein Reasoning-Probe ist nur sinnvoll, wenn ein Adapter einen expliziten Mechanismus kennt und testet: etwa ein `thinking`-/`reasoning`-/`effort`-Argument oder ein dokumentiertes Response-Feld. Anthropic und Gemini liefern dafür bereits maschinenlesbare Signale; OpenRouter unterscheidet sogar `reasoning` und `include_reasoning`. citeturn14view0turn14view3turn19view0

**Context Window.** Hier würde ich ausdrücklich *keinen* automatischen Binary Search mit riesigen Prompts ausführen. Das wäre teuer, langsam und kann Quoten verbrauchen. Besser:

```text
declared maximum      = Provider/Registry/Override
observed lower bound  = größte erfolgreich gesendete Eingabe
observed upper bound  = aus explizitem context-limit error
```

Dann kann ein späterer natürlicher Request die Bounds verbessern.

### Probes sollten versioniert werden

Ein Probe-Ergebnis muss an folgende Dinge gebunden sein:

```text
endpoint fingerprint
account/tenant scope
model ID
API mode/version
probe suite version
probe request shape version
observed timestamp
```

Wenn Sie später einen Tool-Probe verbessern, darf ein altes Ergebnis nicht stillschweigend dieselbe Bedeutung behalten.

Probing sollte außerdem konfigurierbar sein:

```yaml
probing:
  mode: required_capabilities_only
  max_cost_per_discovery: ...
  allow_external_requests: true
  use_user_data: false
```

Gerade bei BYOK-/institutionellen Umgebungen sollte nie ungefragt echter Nutzinhalt für Capability-Probes verwendet werden.


## Einheitliche Semantik für Reasoning, Tools, Structured Output und Skills

### Reasoning ist kein Boolean

Die vorhandenen APIs zeigen bereits mindestens vier verschiedene Fragen:

```text
Kann das Modell überhaupt einen speziellen Reasoning/Thinking-Modus?
Kann der Benutzer ihn konfigurieren?
Wie wird er konfiguriert?
Wird irgendeine Reasoning-Repräsentation zurückgegeben?
```

Anthropic veröffentlicht getrennt `thinking` und `effort`; Gemini veröffentlicht im Model Resource zunächst ein einfacheres `thinking`-Flag; OpenRouter unterscheidet `reasoning` und `include_reasoning`. Diese Begriffe dürfen nicht in ein einziges `reasoning=true` kollabieren. citeturn14view0turn14view3turn19view0

Empfohlen:

```yaml
reasoning:
  availability:
    state: supported

  control:
    state: supported
    kind:
      # extensible enum/list:
      # none
      # boolean
      # effort_levels
      # token_budget
      # adaptive
      # provider_defined
    values: []

  output:
    trace_visibility:
      # none / summary / raw / provider_defined / unknown
    replayable_state:
      state: unknown

  billing:
    separately_metered:
      state: unknown
```

Ein Workflow mit:

```yaml
requires:
  reasoning:
    minimum: available
```

fragt dann nur, ob ein expliziter Reasoning-Modus existiert.

Ein Workflow, der zwingend steuerbares Reasoning benötigt, kann dagegen schreiben:

```yaml
requires:
  reasoning:
    control:
      any_of:
        - effort_levels
        - token_budget
        - adaptive
```

ACP passt gut in dieselbe Semantik, allerdings auf Agent-Ebene: es kann eine Session-Konfigurationsoption ausdrücklich als `thought_level` kategorisieren. Das beweist, dass der Agent eine Reasoning-Einstellung anbietet, nicht automatisch, wie das darunterliegende LLM sie implementiert. citeturn21view1turn21view2

### „Tool Use“ sollte in mindestens vier Capabilities zerlegt werden

Ein universelles `tools=true` ist besonders problematisch. Ich würde unterscheiden:

```yaml
tools:
  client_defined_calls:
    state: ...

  provider_managed:
    web_search: ...
    code_execution: ...
    file_search: ...
    computer_use: ...

  execution_controls:
    tool_choice: ...
    parallel_calls: ...
    strict_argument_schema: ...

  external_protocols:
    mcp_client:
      state: ...
```

**Client-defined Function Calling** bedeutet: Die Anwendung gibt Toolbeschreibungen/Schemas an das Modell bzw. die API, und die Antwort enthält einen strukturierten Call.

**Provider-managed tools** sind dagegen Fähigkeiten wie Web Search oder Code Execution, die der Provider selbst ausführt. Anthropics aktuelle Model Metadata demonstriert diese Trennung mit `server_tools`. citeturn14view0

**MCP connectivity** ist wiederum primär eine Harness-/Client-Eigenschaft. ACP kann explizit anzeigen, dass ein Agent sich mit MCP-Servern über HTTP verbinden kann. citeturn21view0turn21view3

Und **MCP `tools/list`** beantwortet eine vierte Frage: welche konkreten externen Tools in dieser Session verfügbar sind und wie ihre Schemas aussehen. citeturn14view2

Damit kann ein Workflow präzise formulieren:

```yaml
requires:
  tools:
    client_defined_calls: true
```

oder:

```yaml
requires:
  agent:
    mcp_client: true
  mcp_tools:
    - "search_papers"
```

Das sind fundamental verschiedene Anforderungen.

### Structured Output sollte ein Capability-Level sein

Ich empfehle eine Hierarchie statt `structured_output: bool`:

```text
unknown
│
├─ json_syntax
│    Ausgabe wird als syntaktisch valides JSON garantiert
│
├─ json_schema_best_effort
│    Schema wird angefordert / validiert, aber nicht zwingend erzeugungsseitig garantiert
│
├─ json_schema_enforced
│    Provider beschreibt Schema-Constrained Output als native Garantie
│
└─ tool_argument_schema
     Schema gilt nur für Toolargumente, nicht für die normale Modellantwort
```

Dazu:

```yaml
structured_output:
  json_syntax:
    state: supported

  json_schema:
    state: supported
    enforcement: native
    dialect: null
    restrictions: {}

  tool_arguments:
    schema_constrained:
      state: supported
```

Anthropic liefert inzwischen ein `structured_outputs.supported`-Signal, aber ein solches Einzel-Flag sagt noch nicht alles über JSON-Schema-Dialekt, Einschränkungen oder den exakten Enforcement-Mechanismus aus. citeturn14view0

LiteLLM macht den Unterschied besonders sichtbar: die Dokumentation spricht von Modellen, die `response_schema` nativ akzeptieren, und daneben von optionaler clientseitiger Validierung. Eine Anwendung sollte diese beiden Fälle nicht als identische Capability behandeln. citeturn15search1

### „Skills“ sind primär Agent- und Runtime-Metadaten

Für „Skills“ existiert in den untersuchten Modelllisten **kein providerübergreifender Model-Standard**. Auch ACP hat im Kern eine strukturierte Capability-Matrix für Prompttypen, MCP und Sessionfeatures, aber kein universelles `skills[]`-Feld im gezeigten Agent-Capability-Contract. ACP erlaubt allerdings Erweiterungen und sagt ausdrücklich, dass Clients unbekannte Kategorien robust behandeln müssen. citeturn21view0turn21view2

Daher sollte Ihr Schema Skills bewusst auf die Agent-Ebene setzen:

```yaml
agent:
  skills:
    state: unknown

    advertised:
      - namespace: "claude-code"
        id: "..."
        version: null

    discovery:
      mechanism: null
```

Ein Adapter für eine konkrete CLI kann ihre native Skill-/Plugin-/Command-Discovery verwenden. Wo es keine solche gibt, bleibt der Wert `unknown` oder wird explizit durch Projektkonfiguration gesetzt.

**MCP-Tools sollten nicht automatisch „Skills“ heißen.** Ein MCP-Tool ist ein Tool mit Protokollvertrag; ein Skill kann zusätzlich Prompting, Dateien, Instruktionen, mehrere Tools und Agentlogik umfassen. Diese Semantik getrennt zu halten vermeidet spätere Migrationsprobleme.


## Reproduzierbare Resolution und Run-Versionierung

Der wichtigste Teil für Auditierbarkeit ist nicht nur das Capability-Schema, sondern die Frage: **„Welche Fakten hielt der Scheduler genau in diesem Run für wahr?“**

Ich würde deshalb zwei Hashes statt nur einer Versionsnummer speichern.

### Semantischer Capability-Fingerprint

Canonical JSON über ausschließlich die **aufgelösten, workflowrelevanten Werte**:

```text
capability_fingerprint =
    SHA256(
      canonical_json(
        schema_version,
        subject identity,
        resolved capability values,
        scopes,
        constraints
      )
    )
```

Ändert sich nur `fetched_at`, bleibt dieser Hash identisch.

### Evidence-Snapshot-ID

Zusätzlich:

```text
snapshot_id =
    SHA256(
      capability_fingerprint
      + resolver_version
      + provider_adapter_version
      + registry source revisions
      + provider response hashes
      + override revision
      + probe suite version
    )
```

Damit können zwei Runs dieselben Fähigkeiten angenommen haben, aber aus unterschiedlichen Registry-/API-Ständen stammen.

Für jede externe Quelle sollte möglichst eine stabile Revision gespeichert werden:

```yaml
sources:
  - type: models_dev
    revision: "<git commit / response hash>"
    fetched_at: ...

  - type: litellm
    revision: "<git commit / ETag / response hash>"
    fetched_at: ...

  - type: provider_api
    revision: null
    response_sha256: "..."
    fetched_at: ...

  - type: project_override
    revision: "git:abc123"
```

Das ist gerade bei Community-Registern wichtig, weil deren Daten laufend geändert werden. Models.dev wird aus Repository-TOMLs generiert und LiteLLM pflegt seine Capability-/Pricing-Map per Pull Request; LiteLLM lädt sogar explizit die aktuelle GitHub-Version mit lokalem Fallback. citeturn19view2turn19view3turn19view4

### Der Run sollte auch die Entscheidung speichern

Nicht nur:

```text
model = X
snapshot = abc
```

sondern:

```yaml
selection:
  requirements:
    reasoning:
      minimum: available
    image_input: required
    context:
      min_input_tokens: 100000
    tools:
      client_defined_calls: required
    structured_output:
      minimum: json_schema_enforced

  result:
    model: "endpoint-model-id"
    capability_snapshot: "sha256:..."

  evaluations:
    reasoning: satisfied
    image_input: satisfied
    context: satisfied
    tools: satisfied
    structured_output: satisfied
```

Dann lässt sich Monate später nicht nur rekonstruieren, **welches Modell** lief, sondern auch **warum der Resolver es damals als kompatibel ansah**.

### Dreiwertiges Matching statt verstecktem Boolean

Bei der Workflow-Auswahl sollte das Ergebnis einer Requirement-Prüfung nicht nur true/false sein:

```text
SATISFIED
UNSATISFIED
INDETERMINATE
```

Beispiel:

```text
Requirement: image input required
Capability: unknown
→ INDETERMINATE
```

und nicht `false`.

Daraus können unterschiedliche Policies entstehen:

```yaml
resolution_policy:
  unknown:
    required_capability: probe_then_reject
    optional_capability: allow
```

oder für eine weniger strikte interaktive Anwendung:

```yaml
resolution_policy:
  unknown:
    required_capability: allow_with_warning
```

Das ist ein zentraler Mechanismus, um neue Modelle, unbekannte akademische Hosts und zukünftige API-Erweiterungen nutzen zu können, ohne gleichzeitig stillschweigend Fähigkeiten zu erfinden.

### Empfohlene Source-Adapter-Schnittstelle

Technisch würde ich den Kern auf eine kleine, providerunabhängige Schnittstelle reduzieren:

```typescript
interface CapabilitySource {
  discoverModels(ctx: DiscoveryContext): Promise<ModelClaim[]>;

  enrichModel?(
    model: EndpointModelIdentity,
    ctx: DiscoveryContext
  ): Promise<CapabilityClaim[]>;

  probe?(
    model: EndpointModelIdentity,
    needs: CapabilityPath[],
    ctx: ProbeContext
  ): Promise<CapabilityClaim[]>;

  sourceRevision(): Promise<SourceRevision>;
}
```

Provider-Adapter:

```text
OpenAIAdapter
AnthropicAdapter
GeminiAdapter
OllamaAdapter
OpenAICompatibleAdapter
ACPAgentAdapter
```

Registry-Adapter:

```text
ModelsDevSource
LiteLLMSource
OpenRouterSource
```

und lokal:

```text
UserOverrideSource
ProjectOverrideSource
ProbeResultSource
LastKnownGoodSource
```

Der Resolver sieht anschließend **nur normalisierte Claims**, nicht die ursprünglichen Anbieterformate.

Das ist der entscheidende Abstraktionspunkt: Neue Modellfamilien brauchen dann normalerweise **keinen Code-Change**. Neue Providerfelder oder neue Protokollfeatures können einen Adapter-Update erfordern, aber nicht jede monatliche Modellveröffentlichung.

### Praktische Priorisierung

Für eine erste produktive Implementierung würde ich in dieser Reihenfolge bauen:

**Zuerst** den Claim-/Evidence-/Scope-Datentyp und `unknown`-fähiges Requirement Matching. Ohne diese Grundlage wird jeder spätere Provideradapter Sonderfälle erzeugen.

**Danach** Live-Discovery für OpenAI-kompatibel, Anthropic, Gemini und Ollama. Anthropic und Gemini liefern bereits nativ genügend Metadaten, um die Normalisierung gut zu testen; OpenAI zeigt den Gegenfall eines extrem dünnen Endpunkts. citeturn20view0turn14view0turn14view3turn20view1

**Dann** Models.dev und LiteLLM als gecachte, revisionsgebundene Registries. Models.dev eignet sich hervorragend für kanonische Identität und Model-vs.-Provider-Trennung; LiteLLM ergänzt eine sehr breite Feature- und Pricing-Matrix. citeturn19view2turn19view3

**Danach** OpenRouter als besonders reichhaltige Provider-/Brokerquelle und ACP als eigene Agent-Layer. citeturn19view0turn21view0turn21view2

**Erst anschließend** aktive Probes, und zwar nur zur Auflösung von Capabilities, die ein konkreter Workflow tatsächlich benötigt.

Der langfristig robuste Kern wäre damit nicht eine ständig zu pflegende Tabelle wie

```text
Model X → tools=true, context=200k
```

sondern ein nachvollziehbares Evidence-System:

```text
"Für Endpoint E, Account-Scope A und Model-ID M
 galt am 19.10.2026 gemäß Provider-Response P,
 Registry-Revisionen R1/R2, Probe-Suite V
 und Projekt-Override O folgender Capability-Snapshot S."
```

Genau diese Form bleibt auch dann funktionsfähig, wenn sich Modellnamen, Anbieter, Context Windows, Reasoning-Modi, Toolprotokolle und Preismodelle über die nächsten fünf Jahre mehrfach ändern. Die heutigen APIs zeigen bereits, dass Capability-Metadaten in diese Richtung wachsen — besonders Anthropic, Gemini, OpenRouter und Models.dev — während ACP und MCP zugleich deutlich machen, dass **Modell-, Endpoint-, Tool- und Agentfähigkeiten getrennte Ebenen bleiben müssen**. citeturn14view0turn14view3turn19view0turn19view2turn21view0turn14view2
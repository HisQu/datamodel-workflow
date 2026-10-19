# Sichere Skills und LLM-erzeugte Tools auf dem Rechner des Nutzers

## Zielbild und Empfehlung

**Stand: 19. Oktober 2026.** Für die beschriebene Architektur würde ich Skills, Tools und deren Ausführung bewusst als drei getrennte Schichten behandeln:

1. **Skills sind portable Agenten-Anleitungen.** Der kanonische Skill bleibt möglichst nah am offenen Agent-Skills-Format: `SKILL.md` mit `name` und `description`, optional `scripts/`, `references/` und `assets/`. Harness-spezifische Metadaten werden beim Installieren als Projektion erzeugt, nicht in das portable Kernformat hineingezogen. Das entspricht dem aktuellen Agent-Skills-Standard und seiner Progressive-Disclosure-Idee. citeturn0search0turn2search0
2. **Tools sind unveränderliche, versionierte Ausführungsartefakte.** Ihr kanonischer Vertrag ist **ein eigenes Manifest mit JSON Schema 2020-12 für Input und Output**, ergänzt um Runtime, Capabilities, Limits, Dependency-Lock und Determinismus. MCP wird daraus generiert; MCP selbst sollte nicht das vollständige interne Manifest sein. Die aktuelle MCP-Spezifikation vom 28. Juli 2026 verwendet für `inputSchema` und optional `outputSchema` JSON Schema und nimmt ohne `$schema` Draft 2020-12 an. citeturn16search13turn17view0
3. **Die Sicherheitsgrenze liegt im lokalen Connector, nicht im Skill und nicht im LLM.** Ein Skill darf eine gewünschte Operation beschreiben; eine Manifestangabe darf gewünschte Capabilities deklarieren; **nur der Connector entscheidet**, ob die bereits freigegebene Content-ID ausgeführt werden darf und welche tatsächlichen Rechte der Prozess bekommt. MCP weist selbst darauf hin, dass Tool-Metadaten bzw. Annotationen nicht blind vertraut werden dürfen und dass sensible Tool-Aufrufe durch Benutzerkontrolle, Inputvalidierung, Timeouts und Auditierung abgesichert werden sollen. citeturn17view0

Die empfohlene Ausführungsarchitektur ist daher:

```text
Claude Code / Codex / Copilot / anderer Harness
                 │
          Skill oder MCP
                 │
                 ▼
        lokaler Node-Connector
                 │
        ┌────────┴─────────┐
        │                  │
  Digest + Approval   Input-Schema
        │                  │
        └────────┬─────────┘
                 ▼
        Input in Run-Dir stagen
                 │
                 ▼
    OS-Sandbox + Runtime-Sandbox
                 │
      ┌──────────┴───────────┐
      │                      │
   Deno/WASI          gepinntes Python
      │                      │
      └──────────┬───────────┘
                 │
          Capability Broker
   Dateien / HTTP / LLM / Secrets
                 │
                 ▼
      Output-Schema + Größenlimit
                 │
                 ▼
              Agent
```

Für den **Default-Tool-Runner** empfehle ich **Deno**. Deno verweigert standardmäßig Dateisystem-, Netzwerk-, Environment- und Subprozesszugriff und kann Rechte ressourcengenau vergeben. In der aktuellen Dokumentation gibt es außerdem einen Permission Broker, der Entscheidungen über einen Unix-Socket beziehungsweise unter Windows über eine Named Pipe an einen externen Prozess delegieren kann – das passt nahezu ideal zu Ihrem Node-Connector. citeturn20view3

Deno allein ist allerdings **nicht die einzige Sicherheitsgrenze**. Deno weist selbst darauf hin, dass für vollständig unvertrauenswürdigen Code Defense-in-Depth sinnvoll ist. Besonders `--allow-run` und native FFI-Rechte sind gefährlich, weil damit die Runtime-Sandbox faktisch verlassen werden kann. Der initiale statische Import-Graph wird außerdem geladen, ohne die normalen I/O-Permissions abzufragen; deshalb müssen Abhängigkeiten bereits beim Build/Review aufgelöst und zur Laufzeit offline beziehungsweise frozen verwendet werden. citeturn20view3

Für höhere Assurance sollte zusätzlich **WebAssembly/WASI über Wasmtime** unterstützt werden. WebAssembly beschränkt Speicherzugriffe auf bounds-geprüften linearen Speicher; Außenweltzugriffe existieren nur über explizit gelinkte Imports. Wasmtime beschreibt die Ausführung unvertrauenswürdigen Codes ausdrücklich als Kernziel und nutzt für WASI einen Capability-basierten Dateisystemzugriff. citeturn20view1

**Node.js sollte Connector bleiben, aber nicht Ihre primäre Sandbox für LLM-generierte Tools werden.** Die Node-Dokumentation sagt ausdrücklich, dass das Permission Model nicht als Schutz gegen bösartigen Code gedacht ist. Es kann Zugriffe reduzieren und ist nützlich als zusätzliche Sicherheitsleine, aber nicht als Isolation Boundary für möglicherweise feindlichen Code. citeturn10view1turn11view0

Die wichtigste architektonische Entscheidung ist darüber hinaus, **direkte Capabilities weitgehend durch brokered capabilities zu ersetzen**. Ein Tool sollte normalerweise weder API-Keys noch die echte Home-Directory-Struktur noch freie Netzwerk-Sockets sehen. Der Connector kopiert freigegebene Dateien in einen temporären Run-Bereich, reicht dem Tool nur diesen Bereich und bietet für HTTP- oder LLM-Aufrufe einen streng validierten RPC-Broker an. Dadurch bleibt beispielsweise ein OpenAI-, Anthropic- oder Datenbank-Token vollständig außerhalb des Tool-Prozesses.

## Agent Skills und Kompatibilität mit Claude Code, Codex und anderen Harnesses

### Der portable Kern des Agent-Skills-Formats

Die aktuelle offene Agent-Skills-Spezifikation definiert einen Skill als Verzeichnis mit mindestens einer `SKILL.md`. Diese Datei beginnt mit YAML-Frontmatter und enthält danach Markdown-Instruktionen. Erforderlich sind `name` und `description`; standardisiert sind außerdem unter anderem `license`, `compatibility` und eine `metadata`-Map. Übliche optionale Verzeichnisse sind `scripts/`, `references/` und `assets/`. Der Name ist auf Kleinbuchstaben, Ziffern und Bindestriche eingeschränkt; die Beschreibung soll nicht nur erklären, was der Skill tut, sondern auch, wann er relevant ist. citeturn0search0turn6search8

Der Standard basiert auf **Progressive Disclosure**: Zur Discovery sieht ein Agent zunächst nur Name und Beschreibung; bei Aktivierung wird die vollständige `SKILL.md` geladen; zusätzliche Referenzen oder Skripte werden erst bei Bedarf verwendet. Das ist für Ihr System besonders attraktiv, weil eine große Skill-Bibliothek deshalb nicht vollständig in jedem Agentenkontext liegen muss. citeturn2search0

Daraus folgt für Ihre Datenstruktur:

```text
skill artifact
├── SKILL.md
├── scripts/       # optional, möglichst nur dünne Connector-Adapter
├── references/    # optional
└── assets/        # optional
```

**Das `SKILL.md`-Kernformat sollte keine Sicherheitsrichtlinie darstellen.** Capabilities, Ressourcenlimits und Approval-Informationen gehören in das Tool-Manifest beziehungsweise in Ihre lokale Policy-Datenbank, nicht in die natürlichsprachliche Skill-Anleitung.

### Claude Code

Claude Code verwendet Skills sowohl aus persönlichen als auch aus projektbezogenen Verzeichnissen. Anthropic dokumentiert unter anderem `~/.claude/skills/.../SKILL.md` für persönliche Skills und `.claude/skills/` im Projekt. Claude vergleicht Anfragen mit den Skill-Beschreibungen und lädt passende Skills on demand. citeturn5search1turn5search5

Anthropics Agent-Skills-Dokumentation beschreibt außerdem die Ausführung gebündelter Ressourcen sehr konkret: Wird ein Skill ausgewählt, kann Claude über seine Shell-/Code-Ausführungsumgebung die `SKILL.md` und weitere Dateien lesen; Skripte können ausgeführt werden, ohne dass ihr kompletter Quelltext in den Modellkontext kopiert werden muss. citeturn6search20

Claude bietet zusätzliche, host-spezifische Metadaten wie Tool-Einschränkungen. Solche Erweiterungen sind nützlich für UX und Agentensteuerung, sollten aber **nicht Ihre eigentliche Security Boundary** sein. Die portable Version eines Skills sollte ohne Claude-spezifische Frontmatter semantisch vollständig bleiben.

### Codex

OpenAIs aktuelle Skill-Dokumentation folgt demselben Progressive-Disclosure-Modell: Codex beginnt mit Name, Beschreibung und Pfad eines Skills und lädt die komplette `SKILL.md` erst nach Auswahl. Die initiale Skill-Liste ist kontextbegrenzt; die Dokumentation nennt hierfür standardmäßig maximal etwa zwei Prozent des Kontextfensters beziehungsweise 8.000 Zeichen, wenn die Kontextgröße nicht bekannt ist. citeturn4view0

Codex entdeckt Skills heute an mehreren Stellen. Auf Repository-Ebene durchsucht es `.agents/skills` entlang des Pfads vom aktuellen Arbeitsverzeichnis bis zum Repository-Root; Benutzer-Skills liegen unter `$HOME/.agents/skills`, Administrator-Skills können unter `/etc/codex/skills` liegen. Symbolic Links werden unterstützt. Skills können implizit über ihre Beschreibung oder explizit beispielsweise über `/skills` beziehungsweise `$...` gewählt werden. citeturn4view2turn4view0

OpenAI unterstützt zusätzlich `agents/openai.yaml` für Codex-spezifische Darstellung, Invocation-Policy und Tool-Abhängigkeiten. Das ist genau die Art von Erweiterung, die ich **aus dem kanonischen Skill ableiten** würde, statt sie zum gemeinsamen Datenmodell zu erklären. citeturn4view0

### Andere Harnesses

Auch Visual Studio Code/GitHub Copilot hat Agent Skills übernommen. Microsoft dokumentiert die Erkennung von Skills in `.github/skills` und unterstützt zusätzlich `.claude/skills` zur Kompatibilität; die Ressourcen werden bei Bedarf geladen. citeturn7search19

Das spricht dafür, nicht ein bestimmtes Harness-Verzeichnis zum Speicherort der Wahrheit zu machen. Der Connector sollte vielmehr eine **Harness-Projektion** aus demselben unveränderlichen Skill-Artefakt erzeugen:

| Kanonischer Datensatz | Projektion |
|---|---|
| `skill:paper-analysis@sha256:…` | `.claude/skills/paper-analysis/` |
| derselbe Digest | `.agents/skills/paper-analysis/` |
| derselbe Digest | `.github/skills/paper-analysis/` |
| optional | host-spezifische Zusatzdateien wie `agents/openai.yaml` |

So sind Skill-Inhalt und Review identisch, während Discovery-Konventionen des jeweiligen Clients berücksichtigt werden.

### Regeln für maximale Interoperabilität

Der gemeinsame Nenner sollte nur die standardisierten Agent-Skills-Felder verwenden. Pfade sollten innerhalb des Skill-Verzeichnisses relativ sein; absolute Entwicklerpfade gehören weder in `SKILL.md` noch in Skripte. Host-spezifische Variablen wie Claudes `${CLAUDE_SKILL_DIR}` können in einer Claude-Projektion sinnvoll sein, sollten aber nicht Voraussetzung der kanonischen Version werden. Anthropic dokumentiert diese Variable ausdrücklich zur robusten Auflösung gebündelter Skripte. citeturn5search1

Besonders wichtig für Ihr Sicherheitsmodell ist, dass **gebündelte Skill-Skripte möglichst keine Geschäftsfunktion selbst implementieren**. Sie sollten dünne Adapter sein, die einen freigegebenen Tool-Digest an Ihren Connector übergeben. Damit kann ein Agent zwar einen Skill aufrufen, aber nicht durch das direkte Starten eines Skill-Skripts Ihre Tool-Freigabe umgehen.

## Sandbox-Laufzeit und Strategie je Betriebssystem

### Vergleich der Optionen

Die folgende Bewertung ist eine Architekturentscheidung für Ihren konkreten Anwendungsfall und keine Mikrobenchmark. „Start“ meint daher relativ den zusätzlichen Cold-Start-/Prozessaufwand.

| Technik | Sicherheitsniveau für potenziell bösartigen Tool-Code | Portabilität | Start | Python | Urteil |
|---|---:|---:|---:|---:|---|
| **Deno Permissions + Broker** | mittel–hoch, solange `run`/FFI verboten sind | sehr hoch | niedrig | nein | **Default für TS/JS** |
| **Node Permission Model** | niedrig als Security Boundary | sehr hoch | niedrig | nein | Connector-Zusatzschutz, **nicht Sandbox** |
| **Wasmtime/WASI** | hoch | sehr hoch | niedrig nach Precompile | eingeschränkt | **High-Assurance-Tier** |
| **Pyodide** | hoch bezüglich Wasm-Isolation | hoch | mittel | Teilmenge | Spezialfall für Pure Python |
| **Native CPython + OS-Sandbox** | OS-abhängig | mittel | mittel | vollständig | notwendiger Compatibility-Tier |
| **Linux bubblewrap** | hoch bei korrekter Policy | nur Linux | niedrig | vollständig | sehr guter Linux-Layer |
| **Linux Landlock** | mittel als alleiniger Layer | nur Linux, Kernel-abhängig | sehr niedrig | vollständig | gute zusätzliche Einschränkung |
| **Windows AppContainer + Job Object** | hoch für Zugriffsisolation + Ressourcen | nur Windows | niedrig–mittel | vollständig | **empfohlener Windows-Layer** |
| **macOS App Sandbox + Runtime-Layer** | mittel–hoch | nur macOS | niedrig–mittel | grundsätzlich ja | **empfohlener unterstützter Apple-Weg** |
| Rootless Container | hoch, aber Host-Kernel geteilt | mittel | höher | vollständig | optionaler Enterprise-Tier, nicht Default |

### Deno als praktischer Standard

Deno startet ohne Zugriff auf Dateien, Netzwerk, Environment oder Subprozesse. Zugriffe können auf konkrete Pfade, Hosts und Variablen eingeschränkt werden; Deny-Regeln können Allow-Regeln übersteuern. Alle Module im selben Thread teilen allerdings dieselben Rechte. citeturn20view3

Für Ihren Connector ist der aktuelle **Permission Broker** besonders interessant: Anstatt alle Entscheidungen statisch in CLI-Flags zu kodieren, kann Deno Permissions bei einem externen Broker anfragen. Der Node-Connector kann dadurch beispielsweise die Manifest-Regel

```json
{
  "files": [
    { "fromInput": "file", "access": "read" }
  ]
}
```

beim tatsächlichen Run in

```text
allow read:
  C:\...\runs\01J...\in\paper.pdf
deny:
  everything else
```

übersetzen. Auf Unix kann die Broker-Kommunikation über einen Socket und auf Windows über eine Named Pipe erfolgen; die Deno-Dokumentation beschreibt ein fail-closed Verhalten, wenn der Broker nicht erreichbar ist. citeturn20view3

Drei Dinge würde ich hart verbieten:

```text
--allow-run
--allow-ffi
--allow-all
```

`--allow-run` lässt ein externes Programm außerhalb der Deno-Sandbox entstehen; `--allow-ffi` lädt nativen Code. Genau deshalb behandelt Deno solche Rechte als Sandbox-Bypasses beziehungsweise besonders sensible Rechte. citeturn20view3

Auch Dependency-Fetches dürfen nicht erst bei der eigentlichen Ausführung stattfinden. Der initiale statische Import-Graph ist in Deno ein Sonderfall und kann geladen werden, ohne dass die normale `--allow-net`-Permission diesen Ladevorgang verhindert. Deshalb: beim Review/build auflösen, Lockfile erzeugen, alle Artefakte cachen, zur Ausführung `frozen` und offline/cached-only verwenden. citeturn20view3

### Weshalb Node Permissions dafür nicht genügen

Node bietet inzwischen Rechte für Dateisystem, Netzwerk, Prozess-Spawns, Worker, native Add-ons, WASI und weitere Ressourcen. Die Node-Dokumentation macht jedoch eine ungewöhnlich klare Einschränkung: Das Permission Model soll **nicht** gegen bösartigen Code schützen; Node vertraut ausgeführtem Code grundsätzlich. Darüber hinaus existieren Randfälle wie bereits geöffnete File Descriptors und Optionen, die Dateien noch vor Initialisierung der Permission-Schicht verarbeiten. citeturn11view0turn11view2

Deshalb:

> **Node darf den Sandbox-Prozess orchestrieren, sollte aber nicht die einzige Sandbox des Sandbox-Prozesses sein.**

Das gilt insbesondere, wenn der Quellcode von einem LLM geschrieben wurde und ein menschlicher Review Fehler übersehen kann.

### WASI und Pyodide

Für kleine, gut abgrenzbare Berechnungen ist Wasmtime der stärkste plattformübergreifende Baustein dieser Auswahl. WebAssembly-Code kann nicht beliebig Syscalls aufrufen; alle Außenweltinteraktionen müssen über ausdrücklich gelinkte Imports erfolgen, lineare Speicherzugriffe werden bounds-geprüft, und Wasmtime ergänzt dies durch Defense-in-Depth-Maßnahmen. WASI-Dateizugriffe folgen einem Capability-Modell. citeturn20view1

Das prädestiniert WASI für Parser, Transformationen, mathematische Funktionen, Dateiformat-Konverter oder andere Tools, deren I/O sauber als Capabilities modelliert werden kann.

**Python ist dabei der Haken.** Pyodide liefert ein bemerkenswert großes Python-Ökosystem auf WebAssembly, ist aber kein Drop-in-Ersatz für gewöhnliches Desktop-CPython. In der aktuellen Dokumentation fehlen beziehungsweise funktionieren unter anderem `multiprocessing`, Threads und normale Sockets nicht; Module wie `fcntl`, `resource`, `venv`, `msvcrt` und `winreg` sind entfernt. SSL ist eingeschränkt, und HTTP-Verhalten unter Node wird ausdrücklich als nicht vollständig getestet beschrieben. citeturn20view2

Daher würde ich drei Python-Klassen unterscheiden:

| Tool-Typ | Runtime |
|---|---|
| Pure-Python/NumPy-artige Transformation ohne OS-Integration | Pyodide/Wasm möglich |
| Python-Tool mit gewöhnlichen PyPI-Paketen/native Wheels | gepinntes CPython + OS-Sandbox |
| Hochrisiko-Python mit Subprozessen/FFI/Hardwarezugriff | nicht im normalen Tool-Tier; gesonderte Freigabeklasse |

### Linux

Unter Linux ist **bubblewrap + optional Landlock + seccomp** der stärkste leichte Ansatz.

Bubblewrap verwendet unprivilegierte User Namespaces, erzeugt einen neuen Mount-Namespace und kann darin ausschließlich explizit gebundene Teile des Dateisystems sichtbar machen. PID-, IPC-, Netzwerk- und UTS-Namespaces sowie seccomp lassen sich ergänzen. Ohne freigegebenes Netzwerk kann ein eigener Network Namespace nur Loopback enthalten. citeturn15view0

Die Bubblewrap-Autoren weisen allerdings zu Recht darauf hin, dass `bwrap` nur ein Mechanismus zum Bauen einer Sandbox ist: **Die Sicherheit hängt vollständig von den übergebenen Argumenten ab.** Insbesondere können hineingereichte Host-Sockets wie D-Bus eine Sandbox unterlaufen. citeturn15view0

Für Ihren Runner würde ich ungefähr dieses Modell implementieren:

```text
neuer user namespace
neuer mount namespace
neuer PID namespace
neuer network namespace
neue Session

/runner       read-only
/tool         read-only
/in           read-only
/out          read-write
/tmp          tmpfs
/proc         minimal
$HOME         nicht gemountet
D-Bus         nicht gemountet
SSH-Agent     nicht gemountet
Docker socket nicht gemountet
```

Landlock kann zusätzlich Dateizugriffe einschränken und ist explizit dafür entworfen, dass **unprivilegierte Prozesse sich selbst und ihre Nachfahren weiter beschränken**. Die Regeln können bestehende Systemrechte nur reduzieren, nicht erweitern. citeturn13search6turn13search18

Das Linux-Limit muss offen benannt werden: Bubblewrap benötigt funktionierende unprivilegierte User Namespaces; einige gehärtete oder ältere Unternehmenssysteme deaktivieren sie. Landlock hängt vom Kernel und dessen aktivierter Landlock-Unterstützung ab. Der Connector muss deshalb beim Start ein Capability-Profil des Hosts bestimmen und bei fehlender Isolation entweder auf WASI ausweichen oder den betreffenden nativen Tool-Typ als „nicht sicher ausführbar“ markieren. citeturn15view0turn13search6

### Windows

Unter Windows würde ich **AppContainer für Zugriffsisolation und Job Objects für Ressourcen/Prozessbaum** kombinieren.

Microsoft beschreibt AppContainer als Isolation für Dateien, Registry, Netzwerk, Geräte, Prozesse und andere Systemressourcen. Nicht freigegebene Ressourcen sind standardmäßig nicht erreichbar; Zugriff kann über Capabilities beziehungsweise ACLs gezielt eröffnet werden. Microsoft dokumentiert inzwischen auch ausdrücklich das Starten klassischer Win32-Prozesse in AppContainern. citeturn13search0turn13search12

**Job Objects sind der komplementäre Ressourcenmechanismus.** Sie können einen Prozessbaum zusammenfassen, CPU-/Arbeitsmengen- und weitere Limits anwenden und beim Schließen des Job Handles mit `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` die zugehörigen Prozesse beenden. Job Objects sind jedoch nicht der Dateisystem-/Netzwerk-Sandbox-Ersatz; diese Rolle übernimmt AppContainer. citeturn14search8turn14search2

Praktisch würde ich pro Run einen Wegwerfbereich anlegen:

```text
%LOCALAPPDATA%\YourApp\runs\<run-id>\
    in\
    out\
    tmp\
```

Der Connector liest die ursprünglich freigegebene Benutzerdatei selbst und kopiert sie nach `in`. Der AppContainer erhält lediglich Zugriff auf diesen Run-Bereich. Damit müssen Sie einem fremden Tool keine ACL auf `C:\Users\Alice\Documents\...` geben und reduzieren Symlink-/Pfad- und Persistenzprobleme.

Netzwerk sollte selbst in einem Netzwerk-fähigen AppContainer möglichst **über den Connector gebrokert** werden. Eine Manifestregel wie

```text
GET https://api.crossref.org/*
max 5 MiB
max 3 requests
no credentials
```

ist deutlich präziser als ein allgemeines „darf ins Internet“.

### macOS

Unter macOS ist Apples öffentlich unterstütztes Sandboxing-Modell **App Sandbox**, gesteuert über Entitlements. Entitlements verleihen einem signierten Executable bestimmte Fähigkeiten; App Sandbox ist Apples dokumentierter Mechanismus zur Einschränkung von Anwendungen auf benötigte Ressourcen. citeturn19search0turn20view0

Für ein dynamisches LLM-Tool-System hat App Sandbox allerdings einen strukturellen Nachteil: Viele Rechte sind **Eigenschaften des signierten Host-Executables**, nicht eine frei formulierbare, pro Skript wechselnde Policy wie bei Deno oder bubblewrap.

Darum würde ich macOS so aufbauen:

```text
normaler Connector
       │
       │ staged input + pipe
       ▼
codesignierter Sandbox-Helper
       │
  App Sandbox
       │
  Deno / Python
       │
 keine echten Secrets
 kein freies Home
 Netzwerk idealerweise nur Broker
```

Die eigentlichen Dokumente werden durch den Connector in einen Run-Bereich kopiert. Der Sandbox-Helper benötigt dadurch keinen freien Zugriff auf Benutzerverzeichnisse. Für Internet- und LLM-Aufrufe ist ein Connector-Broker besonders wertvoll, weil damit keine per-Domain veränderbaren macOS-Entitlements erforderlich sind.

`sandbox-exec` würde ich **nicht als strategische Grundlage** eines neuen Produkts wählen. Selbst dort, wo es auf einem Zielsystem noch vorhanden ist, sollte das Produkt nicht von einem älteren, nicht als moderne öffentliche App-Sandbox-Schnittstelle dokumentierten Mechanismus abhängen. Die unterstützte Basis sollte App Sandbox plus Runtime-Isolation beziehungsweise WASI sein. citeturn20view0

Das macOS-Limit sollte im Produkttext ehrlich stehen: Für beliebigen nativen Python-/C-Code gibt es in dieser leichten No-Admin-Architektur keine so komfortabel dynamische per-Run-OS-Policy wie Linux+bubblewrap. Deshalb sind **Staging, Brokered I/O, Deno/WASI und ein eigener signierter Helper** auf macOS besonders wichtig.

## Tool-Manifest, MCP-Projektion und Reproduzierbarkeit

### JSON Schema als Interface-Vertrag

JSON Schema Draft 2020-12 ist weiterhin die aktuelle JSON-Schema-Version. Die MCP-Spezifikation vom Juli 2026 verwendet genau diesen Dialekt standardmäßig für Tool-Inputs und Tool-Outputs. citeturn16search13turn17view0

Damit bietet sich folgende Aufteilung an:

```text
tool.json
  ├── identity
  ├── inputSchema         JSON Schema 2020-12
  ├── outputSchema        JSON Schema 2020-12
  ├── runtime
  ├── capabilities
  ├── resources
  ├── reproducibility
  └── entrypoint
```

Aus diesem Manifest werden automatisch erzeugt:

```text
MCP tool definition
TypeScript types
Python dataclasses / TypedDicts
UI-Formulare
Testdaten-Validator
Capability-Review
Audit-Anzeige
```

MCP sollte also eine **Wire-Projektion** sein:

| Eigenes Manifest | MCP |
|---|---|
| `name` | `name` |
| `description` | `description` |
| `inputSchema` | `inputSchema` |
| `outputSchema` | `outputSchema` |
| Capabilities | nicht als Sicherheitsmechanismus an MCP delegieren |
| Runtime | intern |
| CPU/RAM/Timeout | intern |
| Dependency-Lock | intern |
| Approval/Digest | intern |
| LLM-Policy | intern |

Aktuelles MCP erlaubt `structuredContent`, das gegen ein vorhandenes `outputSchema` validiert werden soll. Server müssen bei deklariertem Output-Schema konforme strukturierte Ergebnisse liefern; Clients sollen sie validieren. MCP empfiehlt außerdem, Inputs zu validieren, Zugriffe zu kontrollieren, Aufrufe zu begrenzen, Outputs zu bereinigen und Tool-Calls zu protokollieren. citeturn17view0

Obwohl MCP inzwischen auch nicht-objektförmige strukturierte Outputs erlaubt, würde ich für eine heterogene Client-Landschaft zunächst **Objekte als Top-Level-Output** bevorzugen. Das vereinfacht Versionierung und spätere Erweiterungen:

```json
{
  "items": [ ... ],
  "warnings": [],
  "meta": { ... }
}
```

statt nur

```json
[ ... ]
```

Das ist eine Kompatibilitätsentscheidung, keine Einschränkung des aktuellen MCP-Standards.

### Empfohlenes Manifest

Ein minimales, aber produktionsfähiges Format könnte so aussehen:

```json
{
  "manifestVersion": 1,
  "name": "research.text-stats",
  "version": "1.0.0",
  "description": "Computes deterministic statistics for a staged UTF-8 text file.",

  "entrypoint": "main.ts",

  "runtime": {
    "kind": "deno",
    "version": "PINNED",
    "runtimeArtifactSet": "deno-runtime-catalog@sha256:..."
  },

  "inputSchema": {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "file": {
        "type": "string",
        "description": "File handle supplied by the connector."
      }
    },
    "required": ["file"]
  },

  "outputSchema": {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "lines": { "type": "integer", "minimum": 0 },
      "words": { "type": "integer", "minimum": 0 },
      "bytes": { "type": "integer", "minimum": 0 }
    },
    "required": ["lines", "words", "bytes"]
  },

  "capabilities": {
    "files": [
      {
        "source": { "input": "file" },
        "access": "read",
        "staging": "copy"
      }
    ],
    "network": "none",
    "environment": [],
    "subprocess": false,
    "ffi": false,
    "llm": {
      "enabled": false
    }
  },

  "limits": {
    "wallTimeMs": 30000,
    "memoryMiB": 256,
    "processes": 1,
    "stdoutBytes": 1048576,
    "stderrBytes": 1048576,
    "outputBytes": 1048576,
    "enforcement": "required"
  },

  "dependencies": {
    "lockfile": "deno.lock",
    "mode": "offline-frozen"
  },

  "reproducibility": {
    "determinism": "deterministic",
    "resultCache": "allowed"
  }
}
```

Wichtig ist, **den Content-Digest nicht in das Artefakt aufzunehmen, dessen Digest er selbst sein soll**. Ein Feld

```json
"artifactDigest": "sha256:..."
```

innerhalb des gehashten `tool.json` erzeugt ein Selbstreferenzproblem. Besser:

```text
registry/reference record
    tool name
    semantic version
    artifact digest
    approval digest
         │
         ▼
immutable CAS object
    tool.json
    main.ts
    deno.lock
    tests/
```

Das Approval-Objekt liegt ebenfalls außerhalb des Tool-Artefakts und bindet sich an dessen Digest.

### Ressourcen und Capabilities sollten deklarativ sein

Capabilities sollten nicht bloß Strings wie `"filesystem": true` sein. Sie sollten genau genug sein, dass sowohl ein Reviewer als auch der Runtime-Broker etwas daraus ableiten kann.

Beispiel eines LLM-fähigen Tools:

```json
"llm": {
  "enabled": true,
  "maxCalls": 2,
  "maxInputTokens": 20000,
  "maxOutputTokens": 4000,
  "allowedPurposes": ["summarization"],
  "credentials": "brokered",
  "dataPolicy": "no-secret-input"
}
```

Beispiel Netzwerk:

```json
"network": {
  "mode": "brokered-http",
  "rules": [
    {
      "scheme": "https",
      "host": "api.crossref.org",
      "methods": ["GET"],
      "maxResponseBytes": 5242880
    }
  ],
  "maxRequests": 5
}
```

Ein Redirect wird vom **Broker erneut gegen dieselbe Policy geprüft**. Andernfalls kann ein scheinbar erlaubter Host zu einer nicht erlaubten Adresse umleiten.

Ein Tool mit `"subprocess": false` bekommt unter Deno niemals `--allow-run`; unter Linux enthält sein seccomp-/namespace-Setup keine unnötigen Host-Integrationen; unter Windows bleibt sein Prozessbaum im Job Object. Deno warnt ausdrücklich davor, Subprozess- und FFI-Rechte als normale Permissions zu behandeln, weil sie andere Einschränkungen umgehen können. citeturn20view3

### Reproduzierbarkeit

Reproduzierbarkeit braucht mehr als eine semantische Versionsnummer. Der eigentliche Run-Identifier sollte mindestens von folgenden Größen abhängen:

```text
tool artifact digest
runtime artifact digest
platform / architecture
dependency lock digest
normalized input
effective capability-policy digest
broker implementation/policy version
external snapshot digests, falls vorhanden
```

Für Python ist `uv.lock` attraktiv: Astrals Dokumentation beschreibt es als plattformübergreifendes Lockfile mit exakten aufgelösten Dependency-Versionen, das für konsistente Installationen eingecheckt werden soll. citeturn19search3turn19search7

Das reicht jedoch nicht, wenn zur Laufzeit wieder „irgendein Python 3.13“ des Nutzers verwendet wird. Für freigegebene Tools sollte der Connector deshalb auch die Runtime pinnen: beispielsweise einen vom Produkt verwalteten CPython-Build pro `{OS, arch}` mit geprüftem Digest. Dasselbe gilt für Deno und Wasmtime.

Für deterministische Tools ist ein Result-Cache sinnvoll. Tools mit Uhrzeit, Zufall, Netzwerk, LLM oder anderen externen Zuständen sollten dagegen standardmäßig

```json
"resultCache": "forbidden"
```

oder

```json
"resultCache": "record-replay-only"
```

erhalten. Wichtig ist die Trennung zwischen **Artefakt-Cache** und **Result-Cache**: Das ausführbare Tool darf immer content-addressed gecacht werden; sein Ergebnis nur, wenn die Semantik dies zulässt.

## Minimales Skill- und Tool-Beispiel

### Skill

Der portable Skill bleibt bewusst klein:

```text
skills/
└── text-stats/
    └── SKILL.md
```

```markdown
---
name: text-stats
description: Computes line, word, and byte statistics when the user asks to inspect the size or basic structure of a local text document.
---

Use the local `research.text-stats` tool for the document.

Pass exactly one user-authorized file to the tool.
Do not read unrelated files and do not replace this tool with arbitrary shell
commands.

Return the statistics and identify the file they refer to.
```

Das reicht für einen vollständig standardkonformen Agent Skill: `name` und `description` sind die notwendigen Discovery-Metadaten, während die restlichen Markdown-Instruktionen erst bei Aktivierung geladen werden. citeturn0search0turn2search0

Falls ein Harness keinen direkten MCP-Zugriff auf Ihr Tool besitzt, kann das Skill-Verzeichnis zusätzlich ein **dünnes Adapter-Skript** enthalten:

```text
text-stats/
├── SKILL.md
└── scripts/
    └── invoke.mjs
```

Dieses Skript sollte nicht selbst die Datei verarbeiten, keine Secrets lesen und kein freies Netzwerk verwenden. Es darf nur den Connector mit einer unveränderlichen Tool-ID beziehungsweise einem Digest aufrufen, vorzugsweise per lokaler Pipe und mit einem strukturierten Request. Damit bleibt dieselbe Approval-Grenze erhalten, egal ob ein Harness über MCP oder über ein Skill-Skript kommt.

### Tool-Code

Ein entsprechendes Deno-Tool kann beinahe trivial bleiben:

```ts
type Input = {
  file: string;
};

type Output = {
  lines: number;
  words: number;
  bytes: number;
};

async function readInput(): Promise<Input> {
  const raw = await new Response(Deno.stdin.readable).text();
  const value: unknown = JSON.parse(raw);

  if (
    typeof value !== "object" ||
    value === null ||
    typeof (value as Record<string, unknown>).file !== "string"
  ) {
    throw new Error("Invalid input");
  }

  return { file: (value as { file: string }).file };
}

const input = await readInput();
const bytes = await Deno.readFile(input.file);
const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);

const result: Output = {
  lines: text.length === 0 ? 0 : text.split(/\r?\n/).length,
  words: (text.match(/\S+/g) ?? []).length,
  bytes: bytes.byteLength,
};

console.log(JSON.stringify(result));
```

Der entscheidende Punkt ist nicht der Code selbst, sondern **wie er gestartet wird**:

```text
1. Connector validiert Input gegen inputSchema.
2. Connector löst den File-Handle auf.
3. Connector kopiert die Datei nach run/<id>/in/.
4. Tool-Digest und Approval werden geprüft.
5. Deno wird mit ausschließlich diesem Read-Pfad gestartet.
6. Netzwerk, Environment, subprocess und FFI bleiben verboten.
7. Wall-Clock- und Output-Limits werden vom Host überwacht.
8. stdout wird als JSON geparst.
9. Ergebnis wird gegen outputSchema validiert.
10. Erst danach gelangt es zu MCP/Agent.
```

Dasselbe Tool kann in MCP ungefähr so projiziert werden:

```json
{
  "name": "research.text-stats",
  "description": "Computes deterministic statistics for a local text file.",
  "inputSchema": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "file": { "type": "string" }
    },
    "required": ["file"]
  },
  "outputSchema": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "lines": { "type": "integer" },
      "words": { "type": "integer" },
      "bytes": { "type": "integer" }
    },
    "required": ["lines", "words", "bytes"]
  }
}
```

Das entspricht unmittelbar der aktuellen MCP-Tool-Struktur mit JSON-Schema-basierten Inputs und Outputs. citeturn17view0

### Python-Variante

Ein Python-Tool würde dasselbe Manifest verwenden, lediglich mit etwa:

```json
"runtime": {
  "kind": "python",
  "version": "PINNED",
  "runtimeArtifactSet": "cpython-...@sha256:..."
},
"dependencies": {
  "manifest": "pyproject.toml",
  "lockfile": "uv.lock",
  "mode": "offline-frozen"
}
```

Die Installation findet beim **Build/Review** statt, nicht beim User-Run. Der lokale Rechner erhält anschließend die bereits gelockte Dependency-Closure beziehungsweise einen validierbaren Cache. `uv.lock` hält die exakt aufgelösten Abhängigkeiten fest und ist für konsistente Installationen über Plattformen hinweg vorgesehen. citeturn19search7

Native Python-Tools erhalten auf Linux die bubblewrap/Landlock-Schicht, auf Windows AppContainer+Job und auf macOS den signierten Sandbox-Helper. Fehlt die erforderliche OS-Isolation und ist der Tool-Typ nicht WASI-kompatibel, sollte die Ausführung **fail closed** statt stillschweigend unsandboxed erfolgen.

## Review und Freigabe von LLM-erzeugten Tools

### Freigabe muss an Bytes gebunden sein, nicht an Namen

Das zentrale Zustandsmodell sollte nicht

```text
tool foo v1.3 = approved
```

lauten, sondern:

```text
artifact sha256:7b9… = approved
```

Eine einzige Änderung an Quelltext, Tests, Manifest oder Dependency-Lock erzeugt einen neuen Digest und macht die alte Freigabe unbrauchbar. Das verhindert eine ganze Klasse von „reviewed version, changed contents“-Fehlern.

Ich würde folgenden Lebenszyklus implementieren:

```text
DRAFT
  ↓
SCHEMA_VALID
  ↓
BUILT
  ↓
STATIC_CHECKED
  ↓
TESTED
  ↓
CAPABILITY_CHECKED
  ↓
HUMAN_REVIEWED
  ↓
APPROVED(digest)
  ↓
EXECUTABLE
```

Jede Inhaltsänderung springt zurück auf `DRAFT`. Eine Änderung der zentralen Sandbox-Policy kann zusätzlich bestehende Freigaben als `REVIEW_STALE` markieren.

MCP selbst empfiehlt einen Human-in-the-loop für Tools, insbesondere sichtbare Tool-Aufrufe und Bestätigung für sensible Operationen. Es verlangt beziehungsweise empfiehlt auf Server- und Clientseite Inputvalidierung, Zugriffskontrolle, Rate Limits, Timeouts und Audit-Logging. citeturn17view0

### Review-Checkliste

| Bereich | Muss vor Freigabe beantwortet werden |
|---|---|
| **Identität** | Sind Tool, Manifest, Lockfile und Tests in genau dem Digest enthalten, der freigegeben wird? |
| **Interface** | Validieren positive und negative Testfälle gegen Input- und Output-Schema? Sind `additionalProperties` bewusst gewählt? |
| **Capabilities** | Sind alle Datei-, Netzwerk-, LLM-, Environment-, Subprozess- und FFI-Rechte notwendig? Könnte eines entfallen? |
| **Dateisystem** | Werden ausschließlich staged Handles benutzt? Gibt es Path-Traversal-, Symlink-, `..`-, UNC-/Device-Path- oder Case-Folding-Probleme? |
| **Netzwerk** | Sind Host, Scheme, Methode, Redirects, Request-Zahl und Antwortgröße begrenzt? Werden Secrets ausschließlich vom Broker verwendet? |
| **Code Injection** | Gibt es Shell-String-Konkatenation, `eval`, `new Function`, dynamische Imports, Template-to-code, SQL-/Regex-/Command-Injection? |
| **Dependencies** | Sind Versionen gelockt, Artefakte bekannt und Install-Skripte beziehungsweise native Extensions ausdrücklich geprüft? |
| **Ressourcen** | Verhalten sich Tool und Tests unter CPU-, RAM-, Dateigrößen-, Prozess-, stdout/stderr- und Timeout-Limits korrekt? |
| **Determinismus** | Sind Uhrzeit, Randomness, Locale, Zeitzone, Netzwerk und LLM-Einflüsse deklariert? Ist Result-Caching wirklich zulässig? |
| **LLM-Nutzung** | Ist Prompt Injection als untrusted data behandelt? Kann Modelloutput neue Rechte erzeugen oder nur normale Daten zurückgeben? |
| **Fehlerfälle** | Werden beschädigte Dateien, extrem große Inputs, ungültiges UTF-8/JSON, Abbrüche und Broker-Fehler fail closed behandelt? |
| **Outputs** | Wird strukturierter Output schema-validiert, größenbegrenzt und vor Terminal-/UI-Darstellung bereinigt? |
| **Tests** | Gibt es neben LLM-erzeugten Happy-Path-Tests auch unabhängig definierte Negativ-, Grenz- und Missbrauchstests? |
| **Review** | Hat der Mensch den eigentlichen Security-relevanten Code gesehen, nicht nur eine vom LLM erzeugte Zusammenfassung? |

Der letzte Punkt ist wichtig: **Vom selben Agenten erzeugter Code plus vom selben Agenten erzeugte Tests sind keine unabhängigen Kontrollen.** LLM-generierte Tests sind sehr nützlich als zusätzliche Coverage, aber das Freigabesignal sollte von deterministischen Checks und dem menschlichen Curator kommen.

### Tests sollten die Capability-Grenze mitprüfen

Nicht nur das fachliche Ergebnis sollte getestet werden. Ein Test-Runner sollte beispielsweise absichtlich prüfen, dass

```text
../secret.txt
~/.ssh/id_ed25519
$HOME
environment token
example.com außerhalb der Allowlist
subprocess spawn
FFI load
```

nicht funktionieren.

Das ist wirksamer als ausschließlich statisch nach verdächtigen Funktionsnamen zu suchen. Deno macht die gewünschte Negativprüfung für Dateisystem, Netzwerk, Environment und Prozesse unmittelbar möglich, solange keine Sandbox-Bypass-Rechte vergeben werden. citeturn20view3

### LLMs und Secrets niemals direkt koppeln

Der Tool-Prozess sollte keine API-Keys als Environment-Variablen erhalten. Das Manifest sagt nur:

```json
"llm": {
  "enabled": true,
  "maxCalls": 1,
  "purpose": "classification"
}
```

Das Tool schickt über einen lokalen, vorgeöffneten Kommunikationskanal etwa:

```json
{
  "operation": "llm.generate",
  "request": {
    "purpose": "classification",
    "messages": [...]
  }
}
```

Der Connector überprüft die Capability, ergänzt serverseitig die Credentials und ruft den Provider auf. Das Tool sieht weder das Token noch andere Provider-Credentials.

Dieses Muster gilt ebenso für Datenbank-Passwörter, OAuth-Refresh-Tokens und Cloud-Secrets. Dadurch bleibt selbst ein Tool mit Prompt-Injection-Bug auf die deklarierte Broker-Operation begrenzt.

### Agentensicherheit ist nicht Tool-Sicherheit

Ein Skill kann Claude oder Codex sagen: „Verwende nur dieses Tool.“ Das ist nützliches Agentenverhalten, aber keine Zugriffskontrolle. Der lokale Runner muss auch dann sicher bleiben, wenn der Agent:

```text
die falschen Argumente übergibt,
einen bösartigen Dateinamen übernimmt,
Prompt Injection folgt,
denselben Call hundertmal wiederholt,
oder versucht, ein nicht genehmigtes Tool direkt aufzurufen.
```

Genau deshalb fordert MCP serverseitige Inputvalidierung und Zugriffskontrolle und empfiehlt clientseitig Confirmation, Ergebnisvalidierung, Timeouts und Audit-Logging. citeturn17view0

Auch Tool-Ausgaben sind untrusted. Wasmtime weist beispielsweise explizit darauf hin, dass Terminal-Control-Sequenzen in Output unerwartete Nebenwirkungen haben können; MCP fordert ebenfalls das Bereinigen von Tool-Outputs. Der Connector sollte daher stdout nie ungefiltert in ein echtes Terminal spiegeln. citeturn20view1turn17view0

## Content-addressed Cache, Lazy Loading und Quellenbasis

### CAS-Modell

Für Tool-Artefakte würde ich keinen Hash über ein gewöhnliches ZIP erzeugen, dessen Metadaten wie Dateireihenfolge oder Zeitstempel schwanken können. Besser ist ein kanonischer Tree-Digest, beispielsweise über sortierte Pfade, Dateityp, ausführbares Bit und Dateiinhalt:

```text
toolDigest =
  SHA256(
    "tool-tree-v1\0" +
    sorted(
      path +
      type +
      normalized-mode +
      size +
      SHA256(contents)
    )
  )
```

Symlinks sollten entweder vollständig verboten oder als expliziter Eintrag mit streng validiertem relativem Ziel modelliert werden. Für LLM-generierte Pakete ist **„keine Symlinks im Tool-Artefakt“** die deutlich einfachere Sicherheitsregel.

Ein lokaler Cache kann so aussehen:

```text
~/.your-app/
├── cas/
│   └── sha256/
│       └── 7b/
│           └── 7b9f.../
│               ├── tool.json
│               ├── main.ts
│               ├── deno.lock
│               └── tests/
│
├── refs/
│   ├── tools/
│   │   └── research.text-stats/
│   │       └── 1.0.0 -> sha256:7b9f...
│   └── skills/
│       └── text-stats/
│           └── 1.0.0 -> sha256:31a...
│
├── approvals/
│   └── sha256-7b9f....json
│
├── views/
│   ├── claude/
│   ├── codex/
│   └── copilot/
│
└── runs/
    └── <run-id>/
        ├── in/
        ├── out/
        └── tmp/
```

CAS-Objekte werden nach erfolgreicher Verifikation read-only behandelt. Ein Download geht zunächst in eine temporäre Datei beziehungsweise ein temporäres Verzeichnis, wird vollständig gehasht und erst anschließend atomar in den CAS verschoben. Eine „Version“ ist lediglich ein benutzerfreundlicher Ref auf einen unveränderlichen Digest.

### Approval als separates, unveränderliches Attest

Ein Freigabedatensatz könnte sein:

```json
{
  "approvalVersion": 1,
  "artifactDigest": "sha256:7b9f...",
  "manifestDigest": "sha256:21a0...",
  "testReportDigest": "sha256:c913...",
  "runtimePolicy": "desktop-sandbox-v4",
  "reviewer": "curator:alice",
  "reviewedAt": "2026-10-19T14:32:00Z",
  "decision": "approved",
  "capabilities": {
    "network": "none",
    "subprocess": false,
    "ffi": false
  },
  "signature": "..."
}
```

Die Ausführungsbedingung lautet dann nicht:

```text
name exists && version approved
```

sondern:

```text
resolved artifact digest
    ==
approved artifact digest

AND effective requested capabilities
    ⊆
approved capabilities

AND host sandbox strength
    >=
manifest minimum
```

Damit kann auch ein manipuliertes lokales Ref nicht stillschweigend andere Bytes starten.

### Lazy Loading von Skills

Agent Skills selbst sind bereits für progressive Kontextladung ausgelegt: Discovery verwendet zunächst Name und Beschreibung, die volle Anleitung und weitere Ressourcen werden später geladen. citeturn2search0

Für Ihr lokales System würde ich diese Idee noch eine Stufe weiterführen:

```text
Registry metadata
      │
      │ Name + description + digest
      ▼
kleines lokales Skill-Projection-Verzeichnis
      │
      │ SKILL.md
      ▼
Agent aktiviert Skill
      │
      ▼
Tool wird angefordert
      │
      ├─ CAS hit → sofort
      │
      └─ CAS miss
            │
            ▼
      Tool-Digest laden
      Hash prüfen
      Approval prüfen
      Runtime/deps bereitstellen
      ausführen
```

So müssen die großen Python-Umgebungen, Modelle oder Binärartefakte eines Tools nicht bereits deshalb installiert werden, weil Codex oder Claude dessen Skill entdecken können.

Für Codex kann man lokal von dessen dokumentierter Symlink-Unterstützung profitieren. Für die gemeinsame Implementierung würde ich mich jedoch **nicht auf Symlinks verlassen**, weil deren Verhalten zwischen Harnesses und Windows-Konfigurationen differiert. Kleine Skill-Projektionen können problemlos echte Verzeichnisse beziehungsweise Kopien sein; nur die schweren Tool-Payloads müssen dedupliziert im CAS liegen. Codex' aktuelle Discovery- und Symlink-Unterstützung ist dokumentiert. citeturn4view2

### Garbage Collection und laufende Prozesse

CAS-GC darf nur Objekte entfernen, die von keinem aktiven Ref, Approval oder Run-Lease gehalten werden:

```text
roots =
    installed refs
  + active workflows
  + approved pinned versions
  + currently executing runs

reachable = closure(roots)

delete = CAS - reachable
```

Ein laufender Prozess erhält eine Lease auf Tool- und Runtime-Digest. Dadurch kann eine parallele Cache-Bereinigung nicht genau die Python-Runtime oder das Wasm-Modul löschen, das gerade ausgeführt wird.

### Result-Caching

Für deterministische Tools:

```text
resultKey =
 SHA256(
   toolDigest
   || runtimeDigest
   || platformAbi
   || canonicalJson(input)
   || effectivePolicyDigest
   || declaredExternalInputDigests
 )
```

Für einen Tool-Call mit HTTP oder LLM sollte dagegen im Normalfall **kein transparentes Result-Caching** erfolgen. Falls Reproduzierbarkeit wichtig ist, kann der Broker die konkrete externe Antwort als content-addressed Input-Artifact persistieren. Ein späterer „replay“-Run arbeitet dann gegen genau diesen Digest statt gegen das Live-Netz.

### Quellenbasis und abschließende Architekturentscheidung

Die wichtigsten Primärquellen für die Empfehlung sind:

| Thema | Primärquelle |
|---|---|
| Agent-Skills-Dateiformat und Frontmatter | Offizielle Agent Skills Specification. citeturn0search0turn6search8 |
| Progressive Disclosure | Agent Skills Overview. citeturn2search0 |
| Claude-Code-Skill-Verzeichnisse und Skriptpfade | Anthropic Claude Code Docs. citeturn5search1turn5search5 |
| Claude-Ausführung gebündelter Skill-Ressourcen | Anthropic Agent Skills Docs. citeturn6search20 |
| Codex Discovery, Invocation und `agents/openai.yaml` | Offizielle OpenAI Skill-Dokumentation. citeturn4view0turn4view2 |
| Weitere Harness-Kompatibilität | VS Code Agent Skills. citeturn7search19 |
| Deno Permission Model und Broker | Deno Security & Permissions. citeturn20view3 |
| Grenzen des Node Permission Models | Node.js Permission Model. citeturn11view0turn11view2 |
| WebAssembly-/WASI-Isolation | Wasmtime Security. citeturn20view1 |
| Python-on-Wasm-Grenzen | Pyodide Python Compatibility. citeturn20view2 |
| Linux-Isolation | Bubblewrap und Linux Landlock. citeturn15view0turn13search6turn13search18 |
| Windows-Isolation | Microsoft AppContainer und Job Objects. citeturn13search0turn13search12turn14search8 |
| macOS-Sandbox | Apple App Sandbox / Entitlements. citeturn20view0turn19search0 |
| MCP Tool Interface und Sicherheitsregeln | MCP Specification 2026-07-28. citeturn17view0 |
| JSON-Schema-Dialekt | JSON Schema Draft 2020-12. citeturn16search13 |
| Python-Lockfiles | uv-Dokumentation. citeturn19search3turn19search7 |

Die daraus resultierende **konkrete Produktempfehlung** ist:

**Node bleibt der Connector und Policy-Enforcer. Deno wird die Standard-Runtime für neue LLM-generierte Tools; `run` und FFI bleiben standardmäßig verboten. Wasmtime/WASI ist der bevorzugte High-Assurance-Tier. Native Python wird als eigener Compatibility-Tier mit gepinntem CPython, `uv.lock` und OS-Sandbox unterstützt. Linux nutzt bubblewrap plus Landlock, Windows AppContainer plus Job Objects, macOS einen signierten App-Sandbox-Helper plus Runtime-Sandbox. Datei-, Netzwerk-, LLM- und Secret-Zugriffe werden nach Möglichkeit über den Connector gebrokert statt direkt freigegeben.**

**Skills bleiben dagegen dünn und standardkonform.** Der Connector projiziert denselben kanonischen Skill nach `.claude/skills`, `.agents/skills` und anderen Harness-Pfaden. Skill-Skripte sind höchstens Adapter auf einen freigegebenen Tool-Digest. Dadurch kann sich das Agenten-Ökosystem weiterentwickeln, ohne dass Discovery-Formate gleichzeitig zu Ihrer Sicherheitsarchitektur werden.

Der wichtigste Invariant des gesamten Systems ist damit sehr klein:

```text
Keine Bytes werden ausgeführt,
wenn nicht genau diese Bytes
unter genau diesen Capabilities
für genau diese Runtime-Klasse
menschlich freigegeben wurden.
```

Und selbst nach dieser Freigabe vertraut der Host dem Tool nicht vollständig: OS-Sandbox, Runtime-Permissions, Capability Broker, Ressourcenlimits, Schema-Validierung und Audit bleiben bei jedem einzelnen Run aktiv.
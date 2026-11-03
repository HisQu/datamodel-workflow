# Glossary

The words DMW uses, each with one meaning.

## Agent {#agent}

An AI agent, such as Claude Code or Codex, that works in a Run. It reads documents and the
data model through DMW's tools and proposes results. It never changes the project by itself.

## Annotation {#annotation}

A marked piece of text with a label, for example "Mara Velt" marked as a person.

## Artifact {#artifact}

A curated, versioned file such as an annotation guideline or an abbreviation table, reviewed
like any item.

## Batch {#batch}

One process schema applied to many documents; each document becomes an ordinary Run.

## Change set {#change-set}

A proposal to change one or more items together. Nothing in it counts until it is merged.
Items that belong together are merged together, or not at all.

## Checks {#checks}

What DMW tests automatically on every change set: whether the data model contradicts itself,
whether a class can have no members, whether data fits the shapes, and whether the competency
questions still get answers. A review is what people do; a check is what DMW runs.

## Competency question {#competency-question}

A question the finished data must answer, such as "Which benefices did a petitioner hold?",
with a query (in SPARQL) that tests it.

## Conflict {#conflict}

A finding that something other items rely on was removed or now contradicts them. Findings are
sorted into conflict, needs inspection and info.

## Content version {#content-version}

The versions of all a project's items at one saved state: its data model, process schemas,
skills, tools and the rest. A merged change set makes a new content version.

## Corpus {#corpus}

The set of documents a project works on. A project can have more than one.

## Curator {#curator}

A person who may approve and merge change sets of a kind, for example the data model.

## Data model {#data-model}

How the project describes its world: classes, properties, shapes and competency questions, kept
in ontology modules. Also called the ontology.

## Data release {#release}

Accepted statements frozen as a checked, licensed set that never changes, checked against the
data model at one content version.

## DMW Connector {#connector}

A small program on your PC that runs the agent with your own subscription. You pair it with
your account once.

## Document {#document}

One unit of work in the corpus, such as one letter or one register entry.

## Download, publish {#export}

Downloading a data release with its provenance, as N-Quads or TriG, or publishing it to
ResearchSpace.

## Fork {#fork}

A copy of a Run up to a chosen Run entry, continued on its own. The original stays as it is.

## Where a Run runs {#host}

A Run's agent runs on one person's PC, through their DMW Connector. A Run is connected while
that DMW Connector is online. **Run on your PC** moves it to yours.

## Item {#item}

Anything a project curates and versions, such as a process schema, a skill or an ontology
module of the data model, across all its versions, with its curators and its lifecycle.

## Label list {#label-list}

The labels annotators may use, each with a description and guidelines.

## Memory {#memory}

A personal note only you and your agents can read in later Runs, with links to the
passages it comes from.

## Process schema {#workflow}

A saved, versioned sequence of steps for a task. What runs is a Run: starting a Run with a
process schema walks you through its steps.

## Project {#project}

A corpus, its data model and the process schemas a team applies to them.

## Provenance {#provenance}

The record of where a result came from: which document version, step, process schema version
and LLM, and who reviewed it. DMW records it; the agent never writes it.

## Review, approve, merge {#review}

What people do with a change set in its Run: mark each section as reviewed, approve the change
set, then merge it as a new version; or send it back, or scrap it. Every decision records who,
when and why.

## Run {#thread}

One piece of work, shown as a chat: messages, the agent's answers, the steps it ran and what
they produced. Several people can write in one Run.

## Segment {#segment}

A part of a document that annotations and results point to, such as a letter's address or one
paragraph.

## Shape {#shape}

A rule data must follow, for example "a benefice belongs to exactly one diocese", written in
SHACL.

## Skill {#skill}

A versioned instruction file for the agent, with a one-sentence description, that can bundle
tools and artifacts.

## Step {#step}

One stage of a process schema.

### Agent step {#step-agent}

Gives the agent a task.

### Person step {#step-human}

Asks someone to answer, review or decide.

### Tool step {#step-tool}

Runs a reviewed program.

### Talk step {#step-talk}

Sends a review's changes back to the agent of the reviewed step.

## Tool {#tool}

A reviewed, versioned program with a declared interface that a step runs on the PC the Run
runs on, or that ships with DMW. Tools, and the skills that bundle them, are the items that can
run code. The first time a tool version runs on a PC, its owner approves it there.

## Version {#version}

A fixed state of something: a document, the data model, a label list, a process schema. A
version never changes; a change makes a new one.

# Glossary

The words DMW uses, each with one meaning.

## Agent {#agent}

An AI agent such as Claude Code or Codex is a program that uses an LLM to carry out tools
it chooses on its own, such as web searches or running commands in the terminal.

In DMW, agents are used within Runs. They read documents and the data model
through DMW's tools and propose changes to the data model.
They cannot make these changes themselves.

## Annotation {#annotation}

A marked piece of text with a label, for example "Mara Velt" marked as a person.

## Artifact {#artifact}

A curated, versioned file such as an annotation guideline or an abbreviation table, which
goes to review like any item.

## Batch {#batch}

Starts Runs of one process schema for many documents. Each document gets
its own Run.

## Change set {#change-set}

A Run's change set collects all the changes to the data model, the corpus or
process schemas that are worked out in the Run. The changes enter the project only
once a curator has reviewed and approved them in a review step.

## Checks {#checks}

DMW runs checks automatically after each step. They test whether proposed
changes would lead to conflicts in the data model. A review is what people do; a check is
what DMW runs.

## Competency question {#competency-question}

A requirement in natural language, phrased as a question that takes expertise to answer.
DMW turns competency questions into SPARQL queries.

## Conflict {#conflict}

A finding that something other items rely on was removed or now contradicts them. Findings are
sorted into Conflict, Needs inspection and Info.

## Content version {#content-version}

The versions of all a project's items at one saved state: data model,
process schemas, skills, tools and the rest. A merged change set makes a new
content version. Old versions are not deleted.

## Corpus {#corpus}

A collection of documents a project works on. A project can have several.

## Curator {#curator}

A person who may approve and merge change sets of one kind, for example for the
data model.

## Data model {#data-model}

How the project describes its world: classes, properties, shapes and competency questions,
kept in ontology modules. The data model contains an ontology, the statements that can be
made within the ontology, and the documentation of how the data model
was built.

## Data release {#release}

Accepted statements, frozen as a checked, licensed set that never changes,
checked against the data model of one content version.

## DMW Connector {#connector}

A small program on your PC that runs the agent with your own subscription. You
pair it with your account once, when you set up DMW.

## Document {#document}

A unit of work in the corpus, such as a letter or a register entry.

## Download, publish {#export}

Download a data release with its provenance, as N-Quads or TriG, or publish it to
ResearchSpace.

## Fork {#fork}

A copy of a Run up to a chosen step, continued on its own. The
original stays as it is. Forks can be handed off to other people.

## Where a Run runs {#host}

A Run's agent runs on one person's PC, through their DMW Connector. A Run
is connected while that DMW Connector is online. **Run on your PC** moves it to
yours.

## Item {#item}

Anything a project curates and versions, such as a process schema, a skill or an
ontology module of the data model, across all its versions, with its curators and
its lifecycle.

## Label list {#label-list}

The labels that may be used when annotating, each with a description and guidelines.

## Memory {#memory}

A personal note only you and your agents can read in later Runs, with
links to the passages it comes from.

## Process schema {#workflow}

A saved, versioned sequence of steps for a task. It can be instantiated as a Run
to work on a task.

## Project {#project}

A corpus, its data model and the process schemas a team applies to it.

## Provenance {#provenance}

The record of where a result came from: which document version, which step, which
process schema version and which LLM, and who looked at it in review.

## Review, approve, merge {#review}

What people do with a change set in its Run: mark each section as reviewed,
approve the change set and then merge it as a new version; or
send it back or scrap it. Every decision records who, when and why.

## Run {#thread}

A piece of work, shown as a chat: messages, the agent's answers, the steps it
ran and what they produced. Several people can write in one Run.

## Segment {#segment}

A part of a document that annotations and results point to, such as a letter's address
or a paragraph.

## Shape {#shape}

A rule data must follow, for example "a benefice belongs to exactly one diocese",
written in SHACL.

## Skill {#skill}

A versioned instruction file for the agent, with a one-sentence description, that
can bundle tools and artifacts.

## Step {#step}

A step in a process schema or in a Run is a clearly defined, self-contained
stage or a single activity. Several such steps in a row can be saved as a
process schema. In a Run, these steps are then applied to a document
one after the other.

### Agent step {#step-agent}

Gives the agent a task.

### Person step {#step-human}

Asks someone to answer, to look at something in review, or to decide.

### Tool step {#step-tool}

Runs an approved program.

### Talk step {#step-talk}

Sends a review's changes back to the agent of the step under review.

## Tool {#tool}

An approved, versioned program with a defined interface that a step runs on the
PC the Run runs on, or that comes with DMW. Tools and the skills that
bundle them are the items that can run code. The first time a tool version runs on a PC,
the person the PC belongs to approves it there.

## Version {#version}

A fixed state of something: a document, the data model, a label list, a
process schema. A version never changes; a change makes a new one.

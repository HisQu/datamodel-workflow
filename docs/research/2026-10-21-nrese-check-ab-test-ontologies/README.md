# Test ontologies of the check A/B comparison (2026-10-21)

The 18 small, fictional test cases DMW's check A/B harness runs through DMW's engine, NRESE and
GraphDB ([results](2026-10-21-nrese-check-ab.md)). Each file is a complete Turtle document; its
header states what a correct OWL 2 RL reasoner and a correct OWL 2 DL reasoner must answer. They are
generated from `tools/nrese-check-ab/dmw_check_ab/fixtures.py`, which is the source; nothing here comes
from a real project, so the files can be shared freely.

Each RL contradiction case targets one rule of the OWL 2 RL/RDF rule set (W3C, "OWL 2 Web Ontology Language
Profiles", section 4.3), named in the description (for example `cax-dw`). The two `closure-chain` files only
test size: a subclass chain whose reasoning closure grows to about 25,000 and 132,000 triples.

| File | What it tests | Expected RL: consistency / unsatisfiable classes | Expected DL: consistency / unsatisfiable classes |
|---|---|---|---|
| [`ok-small`](ok-small.ttl) | A consistent taxonomy with one instance. | consistent / none | consistent / none |
| [`rl-cax-dw`](rl-cax-dw.ttl) | An individual of two disjoint classes (cax-dw). | **inconsistent** / none | **inconsistent** / none |
| [`rl-cax-adc`](rl-cax-adc.ttl) | An individual of two members of an AllDisjointClasses axiom (cax-adc). | **inconsistent** / none | **inconsistent** / none |
| [`rl-cls-nothing2`](rl-cls-nothing2.ttl) | An individual of owl:Nothing (cls-nothing2). | **inconsistent** / none | **inconsistent** / none |
| [`rl-cls-com`](rl-cls-com.ttl) | An individual of a class and of its complement (cls-com). | **inconsistent** / none | **inconsistent** / none |
| [`rl-prp-irp`](rl-prp-irp.ttl) | An irreflexive property related to itself (prp-irp). | **inconsistent** / none | **inconsistent** / none |
| [`rl-prp-asyp`](rl-prp-asyp.ttl) | An asymmetric property related both ways (prp-asyp). | **inconsistent** / none | **inconsistent** / none |
| [`rl-prp-pdw`](rl-prp-pdw.ttl) | Two disjoint properties between the same pair (prp-pdw). | **inconsistent** / none | **inconsistent** / none |
| [`rl-eq-diff1`](rl-eq-diff1.ttl) | Two individuals both the same and different (eq-diff1). | **inconsistent** / none | **inconsistent** / none |
| [`rl-inferred-clash`](rl-inferred-clash.ttl) | A clash only the closure shows: the type comes from a domain axiom. | **inconsistent** / none | **inconsistent** / none |
| [`rl-unsat-two-superclasses`](rl-unsat-two-superclasses.ttl) | A class below two disjoint classes. | consistent / :C | consistent / :C |
| [`rl-unsat-intersection`](rl-unsat-intersection.ttl) | A class equivalent to the intersection of two disjoint classes (scm-int). | consistent / :C | consistent / :C |
| [`dl-unsat-union`](dl-unsat-union.ttl) | A class below a union whose parts are both disjoint with it: only a disjunction shows it. | consistent / none | consistent / :C |
| [`dl-unsat-existential`](dl-unsat-existential.ttl) | A class that needs a p-value in A and allows only p-values in B, which are disjoint. | consistent / none | consistent / :C |
| [`dl-unsat-cardinality`](dl-unsat-cardinality.ttl) | A class that needs two p-values and allows at most one. | consistent / none | consistent / :C |
| [`dl-inconsistent-instance`](dl-inconsistent-instance.ttl) | An individual of a DL-unsatisfiable class: inconsistent in DL, no clash in RL. | consistent / none | **inconsistent** / :C |
| [`closure-chain-100`](closure-chain-100.ttl) | A 100-class subclass chain with 200 individuals at the bottom: the closure's size. | consistent / none | consistent / none |
| [`closure-chain-250`](closure-chain-250.ttl) | A 250-class subclass chain with 400 individuals at the bottom: the closure's size. | consistent / none | consistent / none |

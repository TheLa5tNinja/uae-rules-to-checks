# ADR 0001: A deterministic pipeline with bounded model calls, not an agent

**Status:** accepted · **Date:** 2026-12-10

## Context

The system checks regulated applications and recommends a decision that affects public health and
importers' businesses. Applicant documents are untrusted and may contain hidden instructions. The
authority must be able to explain, test and audit every result.

An agent (a model that plans its own steps and calls tools in a loop) is one option. A fixed pipeline in
which code decides the steps and the model is called only for narrow tasks is the other.

## Decision

Use a fixed pipeline:

1. One model call to extract facts into a strict schema.
2. Deterministic Python for every rule that can be written as code (8 of 10 here).
3. One model call per judgment rule (2 of 10), returning only pass, fail or unsure with a quote.
4. Deterministic policy for the recommendation; any doubt goes to an officer.

The model has **no tools**, cannot take actions, cannot choose which rules to run and cannot see other
applications. The number of model calls per application is fixed (1 + number of judgment rules).

## Why

| Concern | Fixed pipeline | Agent |
|---|---|---|
| Prompt injection | Worst case: one field or one verdict is wrong, and deterministic checks and refer-on-doubt limit the damage | Injected text can redirect the plan and the tool calls, so the attack surface is the whole loop |
| Explainability | Each result maps to one rule, one clause, one check or one quoted verdict | The reasoning path differs run to run and is harder to cite |
| Testing | Each step is tested alone; evals measure every rule and slice | Behaviour depends on paths that are hard to cover |
| Cost and latency | Fixed and predictable (about 3 calls per application here) | Varies with the loop; needs extra limits |
| Audit | Same steps for every case; versioned rulebook; served model recorded | Must log and replay variable traces |
| Model changes | A new model affects only extraction and two judgments, and evals show the effect | A new model can change the plan itself |

The task does not need planning: the rules are known in advance and each can be checked on its own.
Using an agent would add risk without adding capability.

## When an agent would be justified

- Gathering missing evidence across systems (for example querying a registry of accredited certifiers,
  or a previous-shipments database) where the next step depends on what was found.
- Drafting a rulebook from a long regulation, where a human reviews every rule before use (the
  `extract-rules` step already uses a model here, behind quote verification and named approval).

Even then: read-only tools, an allow-list, a step limit, and the same refer-on-doubt policy.

## Consequences

- Rules that need interpretation must be written as narrow judgment questions.
- Adding a rule type means adding a deterministic check or a judgment prompt, plus eval cases with known answers.
- The design stays explainable to an officer, a policy owner and an auditor.

# Safe Multiprofile Validation Orchestration

## 1. Purpose

This document describes the validation orchestrator introduced in the
multiprofile foundation branch. Its goal is to run the existing validation
capabilities (UBL 2.1 Invoice XSD, the historical 19 AIFE BASE business rules)
through a single, explicit chain of resolvers, so that:

- a document is only validated against a schema, parsed by a parser and
  checked by rulesets that were actually resolved for it;
- an unknown or unsupported profile never receives an implicit schema,
  parser or rule bundle;
- the historical service exposed by `validate_invoice` keeps producing the
  same JSON report as before (legacy contract preserved, byte-for-byte on the
  reference corpus, apart from timestamps and output paths).

The orchestration is implemented in `pipeline/validator.py`, the rule
dispatcher in `rules/dispatcher.py` and the explicit validation target in
`profiles/resolution_context.py`. The schema and ruleset resolvers received a
backward-compatible extension to accept an explicit validation target.

## 2. Architecture

There is one execution engine, `validate_document(...)`, and one legacy façade,
`validate_invoice(...)`, which delegates to it. No second pipeline exists and
the report is written exactly once per call.

```text
check_file (input handler)
→ inspect_document + resolve_profile (detection: container / syntax / type / profile)
→ resolve_schema (schema resolver, registry + resource inventory)
→ validate_xsd (real XSD execution; immediate stop on failure)
→ resolve_parser (parser resolver)
→ parser binding call
→ resolve_rulesets (ruleset resolver)
→ dispatch_rules (rule dispatcher)
→ generate_report (single JSON writer)
```

`validate_document` returns a `DocumentValidation` value holding the legacy
report dictionary and an `ExecutionTrace`. The trace records the steps that
really ran, the detection facts, the resolutions obtained from each resolver,
the XSD status and file actually used, the parser used, the rule execution
result and any technical failure, together with the derived
`processing_status`, `compliance_status` and `validation_level`. The trace is
local to the call; no global state is kept between documents.

`validate_invoice(filepath, output_dir)` calls `validate_document` with the
explicit AIFE BASE Invoice validation target and returns the report
dictionary only.

## 3. Detection and explicit validation target

Two notions are kept strictly separate.

- `DetectionResult` (from `profiles/detector.py`) contains only facts observed
  in the document: container format, syntax, syntax version, document type,
  the raw `CustomizationID` / `ProfileID` values, the profile resolved from
  qualified markers (or `None`) and the detection reason. With the current
  registry no document-level marker is qualified, so every real document is
  detected with `resolved_profile_id=None` and `syntax_version=UNKNOWN`.
- `ValidationTargetContext` (from `profiles/resolution_context.py`) carries the
  identifier of a profile explicitly requested by the caller. It holds nothing
  else: no syntax version, no marker, no schema path, no ruleset. The syntax,
  version, document type, schema reference and declared rulesets of the target
  always come from the canonical `ProfileDefinition` in the profile registry.

The orchestrator never rebuilds or alters a `DetectionResult` to make it match
a target. The detection result is passed unchanged, by identity, to the schema
resolver and to the ruleset resolver; the target is passed separately through
the keyword-only `resolution_context` parameter of both resolvers.

Compatibility between observed facts and a target is strict:

- container format, syntax and document type must be known and equal to the
  target profile;
- an observed syntax version that is known must equal the target version;
- a profile positively resolved by detection must be the target itself.

Only two unknowns may be completed by the target: an unknown syntax version and
an absent resolved profile. Any other mismatch (a different profile positively
resolved, a known and different version, a different document type or syntax)
is a controlled refusal produced by the schema resolver. In that case the
target remains the requested one, the trace records
`profile_source=LEGACY_SERVICE_CONTEXT`, and no XSD validation, parser, ruleset
resolution or rule dispatch takes place. An explicit target is therefore never
downgraded to an automatic choice of another profile.

Without a target (`service_context=None`), the engine runs in a prudent mode:
if detection does not positively resolve a profile, the schema resolver
refuses with `UNKNOWN_PROFILE`, the report is rejected with that stable reason
as error code, `xsd_used` is `null`, `sources_validation` is empty, and the
internal compliance status is `NOT_EVALUATED`.

## 4. Schema and capability safety

- The schema resolver selects a schema only for a profile present in the
  registry whose resource is declared in the inventory, enabled, present on
  disk under the project root and matching its recorded SHA-256. Presence of a
  file is never activation.
- `PLANNED` and `UNSUPPORTED` profiles never select a schema, with or without
  an explicit target. With an explicit target, the ruleset resolver also
  refuses a `PLANNED` profile (`UNSUPPORTED_PROFILE`), so a requested target is
  never a way to activate a profile that has not been delivered.
- The XSD path handed to the validator is the resolved relative path anchored
  on the project root, never an internal default. `xsd_used` in the report is
  the basename of the schema that was actually executed, or `null`.
- Two historical gates of the legacy service are kept in the service path
  only: a non-UBL format is rejected with the historical `IRR_TYPE` message,
  and a UBL CreditNote with no resolved profile is reported as
  `UNSUPPORTED_DOCUMENT_TYPE` without executing any schema.

## 5. Parser and rule orchestration

- XSD validation always precedes the parser. An XSD failure stops the chain
  immediately: no parser resolution, no parser call, no ruleset resolution, no
  rule dispatch. Only the lightweight extraction of the invoice identifier
  already used by the historical report is performed.
- The parser is resolved from the syntax, version and document type of the
  resolved schema/target and invoked through the closed parser binding table of
  `pipeline/parser_resolver.py`.
- `declared_rulesets` of the profile is the authority for candidate rulesets;
  catalogue order never injects an undeclared ruleset. The ruleset resolver
  keeps only rulesets that are defined, enabled, implemented and compatible
  with the profile, syntax, document type, parser, model type and available
  code lists. Available code lists are the three constants actually imported
  and executed by the historical rules.
- `dispatch_rules(model, resolution)` executes only `executable_rulesets` of a
  structurally consistent, supported resolution. Implementation identifiers
  are bound through a closed static table to the 19 historical rule functions,
  in canonical order; the rule bodies are unchanged. Ruleset identifiers, then
  implementation identifiers, are deduplicated once per call, so a shared
  implementation runs once and its errors are counted once. Every `RuleError`
  returned by a rule is kept as is, in order. The model is never mutated.
- The dispatcher validates the whole execution plan before calling any rule:
  an undeclared executable ruleset, a missing definition, a disabled ruleset
  or an unbound implementation raises a configuration error without executing
  anything. A coherent refusal (`supported=False`) executes nothing.

## 6. Validation-level ceilings

The profile's `max_validation_level` is a ceiling. It is enforced at the exact
step it concerns and never used to claim a level that was not reached:

| Ceiling | Behaviour |
| --- | --- |
| `NOT_STARTED`, `DETECTION_ONLY` | no schema resolution, no XSD, no parser, no rules; level reported as the detection actually performed |
| `XSD_ONLY` | schema resolution and XSD validation only; stop after the XSD result |
| `PARSED` | XSD and parser; stop after a successful parse, before ruleset resolution and dispatch |
| `SEMANTIC_RULES`, `FULL_PIPELINE` | rulesets resolved and dispatched within the capabilities actually available |

Stopping at a ceiling yields `processing_status=COMPLETED` and
`compliance_status=NOT_EVALUATED`; the legacy report stays rejected (251) with
the stable stop reason `MAX_VALIDATION_LEVEL_REACHED`, because a successful
XSD or parse alone is not semantic compliance.

## 7. Failure handling

- Business violations returned by rules are ordinary results. Technical
  exceptions are not converted into business violations.
- The inventory loading, the schema resolver, the parser resolver, the parser
  call, the ruleset resolver and the dispatcher are each protected by a
  controlled boundary. An unexpected exception there produces a report with
  `TECHNICAL_FAILURE` / `NOT_EVALUATED`, the level actually reached before the
  failure, the original exception kept in memory in the trace, and no further
  step.
- In prudent mode the public message names only the failing step and the
  exception type; neither the exception text nor any local path is published.
  For the legacy service the historical parser message
  `Erreur de parsing UBL : <text>` is kept because the legacy contract
  requires it.
- A rule failure inside the dispatcher raises `DispatchError` with the
  original cause chained and a partial result limited to the rulesets that
  completed entirely; `ruleset_used` never lists a ruleset that did not
  complete.

## 8. Legacy compatibility

- The AIFE BASE Invoice baseline is unchanged: the 19 historical rules run once
  each, through the `AIFE_BASE_INVOICE_V3_19` bundle, on every UBL Invoice
  submitted to `validate_invoice`.
- The legacy JSON contract (keys, order, 250/251 statuses, messages,
  recommendations, `sources_validation`) is preserved. A reference corpus of
  36 reports captured from the previous implementation
  (`tests/fixtures/report_v3_baseline.json`) is compared strictly by the test
  suite; only `date_validation` and the in-memory `_filepath` are normalised.
- The XML security controls (no entity resolution, no network, DOCTYPE
  rejected) remain the first step of the chain in both modes.

## 9. Verification

The following results were obtained on the committed sources:

| Scope | Result |
| --- | --- |
| Directly concerned tests (resolution context, schema resolver, ruleset resolver, multiprofile pipeline) | 132 passed |
| Foundation and integration suite (profile models, registry, detector, resolution context, schema/parser/ruleset resolvers, multiprofile pipeline, end-to-end pipeline) | 317 passed |
| Full test suite | 519 passed |
| `git diff --check` | clean |
| Reference corpus SHA-256 | `e959b6a723d5eb4195d5b61034d6cab0ef5246dfc08dba10f8e79b1dbaa958b2` (unchanged) |

The five warnings emitted by the full suite are `DeprecationWarning` messages
from the SWIG bindings of PyMuPDF and are unrelated to this component.

## 10. Known non-blocking considerations

- With the current registry no profile can be positively detected, so the
  prudent mode stops at detection for every real document; only the explicit
  AIFE BASE Invoice target reaches XSD, parser and rules.
- The legacy parser message publishes the exception text, as required by the
  legacy contract; the prudent mode does not.
- The resource inventory is loaded and hashed on every call of the engine;
  no caching is performed.
- The reference corpus used by the report comparison tests is a separate
  fixture file that must be present alongside the test suite.

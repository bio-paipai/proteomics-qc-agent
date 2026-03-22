# Knowledge Base

## Current state

The software knowledge base is now a built-in, structured layer under:

- `src/proteomics_qc/knowledge/software/*.yaml`

Each profile contains:

- software identity
- knowledge version
- software-version scope
- evidence level
- last reviewed date
- source summary
- structured source entries
- external source entries for official documentation and literature links
- preferred and fallback expression-column hints
- recommended feature fields
- recommended flags to mark
- recommended flags to filter by default
- recommended transform and normalization candidates
- risk notes
- common research-practice notes

Two interpretation rules now matter for runtime behavior:

- `preferred_expression_columns` and `fallback_expression_columns` are mutually exclusive tiers.
  The extractor first tries the preferred family; it only falls back when no preferred abundance columns are found.
  The system no longer mixes multiple abundance semantics such as `LFQ intensity` and raw `Intensity` in one analysis matrix.
- `recommended_normalization_candidates` lists actual normalization methods only.
  Choosing not to normalize is handled by the preprocessing decision layer, not by placing `none` at the front of the candidate list.

## Evidence levels

Current values used in the repository:

- `first_tier_curated`
  Used for the deepest, most exercised path, currently DIA-NN.
- `curated_fixture`
  Used for software families whose knowledge is curated from repository fixtures, recognition rules, and extraction logic.
- `fallback`
  Used for the `other` profile when no software-specific knowledge file is available.

These labels indicate implementation maturity and traceability inside this repository. They do not yet mean formal literature review or external validation.

## Source types

Current source entries may use:

- `internal_public_example`
  Public example files shipped with the repository.
- `internal_fixture`
  Small bundled fixtures used for automated tests.
- `internal_rule`
  Parser rules and field mappings in the repository.
- `internal_code`
  Recognition, extraction, or preprocessing logic that encodes current assumptions.

## External source entries

Profiles can now also carry `external_sources`, typically with:

- `official_doc`
- `literature`

These are intended for:

- official vendor or project documentation
- software manuals
- foundational or representative literature references

The repository still treats these as reference links, not as a full citation-management system.

## What the knowledge base is today

It is:

- an internal, versioned, design-time knowledge layer
- sufficient to drive recognition-aware extraction and preprocessing defaults
- traceable to repository fixtures and code paths

It is not yet:

- a literature-backed citation database
- version-pinned to every vendor release
- graded by formal evidence review

## Recommended next upgrades

If the project needs a more publication-ready knowledge layer, the next steps are:

1. Add external documentation or paper citations to each profile.
2. Add per-source confidence or evidence notes.
3. Split profiles by vendor version family when export schemas differ materially.
4. Add explicit review workflow and reviewer identity metadata.

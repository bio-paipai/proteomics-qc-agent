# Architecture

## Summary

The repository now uses a layered pipeline:

`recognition -> knowledge -> extraction -> views -> initial QC -> preprocessing -> final analysis`

This is a deliberate shift away from the old shape:

`raw table -> thin canonical matrix -> preprocessing`

The new goal is to preserve more software-specific semantics before deriving the analysis matrix.

On top of that core pipeline, the repository now also exposes a persistent conversation layer:

`conversation -> workspace resolution -> intent routing -> core pipeline tools`

## Layers

### 0. Conversation orchestration

Location:

- `src/proteomics_qc/conversation/`

Responsibility:

- parse Chinese/English natural-language workflow requests
- persist session state under `output/.pqc_session/session.json`
- resolve explicit inputs, workspace-derived candidates, and prior session values
- route requests to inspect, preprocess, full QC, or plot-only execution
- stop on unknown formats with a rule-drafting payload instead of forcing generic analysis
- require confirmation for high-risk actions such as sample exclusion, batch correction, forced imputation, or explicit input-mode override

This layer does not replace the core analysis pipeline. It is a workflow orchestrator on top of it for CLI and MCP use.

### 1. Recognition

Location:

- `src/proteomics_qc/recognition/`

Responsibility:

- classify the input into a software family
- return `matched / uncertain / unmatched`
- provide ranked candidates, confidence, and parser-support hints
- generate an LLM handoff prompt when the match is uncertain

This layer does not parse the full file and does not produce analysis matrices.

### 2. Knowledge

Location:

- `src/proteomics_qc/knowledge/`

Responsibility:

- load built-in software knowledge profiles
- define preferred expression columns
- define recommended feature fields and flag columns
- define recommended default filter flags
- define risk notes and research-practice notes
- record evidence level, review date, version scope, and structured source entries

Knowledge profiles are design-time assets. They are loaded automatically and do not require per-run user confirmation.

### 3. Extraction

Location:

- `src/proteomics_qc/extraction/`

Responsibility:

- build a `SoftwareRawBundle`
- preserve expression-column candidates
- preserve protein/gene/description/flag/confidence metadata where available
- preserve sample metadata and provenance
- avoid deleting contaminant/reverse/decoy rows during extraction

This layer is the raw semantic archive for the rest of the system.

### 4. Views

Location:

- `src/proteomics_qc/views/`

Responsibility:

- derive an `AnalysisMatrixView` from a `SoftwareRawBundle`
- choose expression columns for downstream QC and preprocessing
- attach derived value semantics
- emit a recommended preprocessing profile
- keep the raw bundle unchanged

Multiple analysis views can be derived from the same raw bundle.

### 5. Initial QC

Location:

- `src/proteomics_qc/qc/`

Responsibility:

- prepare a preview-ready numeric matrix
- orchestrate analysis-specific initial QC modules
- render preview figures for PCA, sample correlation, missingness, and intensity distribution
- export the matching M00 tables
- surface conservative sample warnings and software-specific risk notes before formal preprocessing

This is a decision-support step, not the final M01 report.

### 6. Preprocessing

Location:

- `src/proteomics_qc/preprocessing.py`

Responsibility:

- apply missing-value token cleanup
- resolve a study-design-aware preprocessing plan
- perform only the allowed preprocessing actions
- generate batch summaries when metadata support them

Preprocessing now consumes `AnalysisMatrixView + ResolvedPreprocessingPlan`, while still emitting a canonical-compatible result object.

### 7. Final analysis

Location:

- `src/proteomics_qc/m01/`
- `src/proteomics_qc/core.py`
- `src/proteomics_qc/reporting.py`

Compatibility shims:

- `src/proteomics_qc/plots.py`
- `src/proteomics_qc/stats.py`

Responsibility:

- run the M01 plotting and summary steps through analysis-specific modules
- generate final figures, tables, and JSON reports
- keep knowledge summary, initial QC, and preprocessing plan in the exported reports

## Main objects

### `WorkflowIntent`

Carries:

- parsed user intent name
- extracted runtime parameters
- reasoning notes
- clarification and confirmation flags

### `ConversationState`

Carries:

- current output/session anchor
- most recent input, workspace, metadata, and runtime overrides
- most recent report path and generated artifacts
- pending confirmation request
- cached workspace manifest summary

### `WorkspaceManifest`

Carries:

- workspace path
- ranked input candidates
- metadata candidates
- existing report files
- recommended input and metadata paths
- clarification warnings when multiple candidates tie

### `WorkflowResult`

Carries:

- user-facing assistant message
- resolved intent and runtime inputs
- executed actions
- artifacts, warnings, and next suggestions
- clarification / confirmation flags
- session path

### `SoftwareKnowledgeProfile`

Carries:

- software identity
- knowledge version, software-version scope, and last-reviewed date
- evidence level and structured sources
- preferred and fallback expression-column hints
- recommended feature fields
- recommended flags to mark or filter by default
- transform and normalization recommendations
- risk notes

### `SoftwareRawBundle`

Carries:

- assay candidates
- expression column candidates
- feature metadata
- sample metadata
- value semantics
- provenance
- extraction warnings

This is the authoritative raw object after extraction.

### `AnalysisMatrixView`

Carries:

- derived expression matrix
- analysis-facing feature metadata
- sample metadata
- recommended preprocessing profile
- derivation report

This is the object used for initial QC and preprocessing.

### `PreprocessingDecision`

Carries:

- inferred study design
- input semantics
- safe auto steps
- recommended steps
- blocked steps
- wizard questions
- default plan and rationale

It records what the system recommends before execution.

### `ResolvedPreprocessingPlan`

Carries:

- resolved filter flags
- resolved filtering mode and threshold
- resolved normalization and batch-summary choices
- user choices
- effective steps and skipped steps
- scientific rationale

### `InitialQCReport`

Carries:

- input summary
- missingness summary
- distribution summary
- flagged samples
- flagged samples
- figure paths
- warnings
- knowledge summary

### `FinalAnalysisReport`

Carries:

- knowledge profile summary
- initial QC summary
- preprocessing plan
- preprocessing and normalization summaries
- batch summary
- M01 analysis outputs

## Control flow in `QualitativeAnalysis`

`QualitativeAnalysis.from_raw()` now does the following:

1. classify the input when `input_mode="auto"`
2. load the corresponding knowledge profile
3. extract a `SoftwareRawBundle`
4. derive an `AnalysisMatrixView`
5. align external metadata if provided
6. generate `initial_qc`
7. build a `PreprocessingDecision`
8. resolve an effective preprocessing plan
9. run preprocessing

`QualitativeAnalysis.from_canonical()` follows the same shape, but starts from the internal canonical package.

## Control flow in the conversation layer

`run_conversation_turn()` now does the following:

1. load the existing session from `output/.pqc_session/session.json`
2. parse the incoming message into a `WorkflowIntent`
3. merge explicit CLI/MCP arguments, parsed parameters, and prior session values
4. optionally scan the workspace and build a `WorkspaceManifest`
5. stop for clarification if no stable input can be resolved
6. stop for confirmation on high-risk actions
7. call the existing `QualitativeAnalysis` / inspect / rule helpers
8. write the updated session and return a structured `WorkflowResult`

## Output model

The pipeline now has two output modes:

- `default`
  - `results/diann_analysis_table.csv`
  - `results/sample_metadata.csv`
  - `tables/M00_pca_coordinates.csv`
  - `tables/M00_sample_correlation_matrix.csv`
  - `tables/M00_sample_identification_counts.csv`
  - `figures/M00A_pca_preview.*`
  - `figures/M00B_sample_correlation.*`
  - `figures/M00C_missingness_overview.*`
  - `figures/M00D_intensity_distribution.*`
  - `reports/preprocessing_report.json`
  - `reports/analysis_report.json`
  - `.pqc_session/session.json`
- `audit`
  - everything in `default`, plus:
  - `intermediate/canonical_package/`
  - `intermediate/raw_bundle_summary.json`
  - `intermediate/analysis_view_summary.json`
  - `intermediate/M01_preprocessed_matrix.csv`
  - `reports/M00_initial_qc.json`
  - `reports/M01_preprocessing_report.json`
  - `reports/M01_qc_report.json`
  - `tables/M01_batch_qc_stats.csv`

The canonical package remains useful as a compatibility and audit layer, but it is no longer the default user-facing output.

When the conversation layer is used, the returned payload additionally includes:

- `assistant_message`
- `intent`
- `resolved_inputs`
- `actions_run`
- `artifacts`
- `warnings`
- `needs_clarification`
- `needs_confirmation`
- `next_suggestions`
- `session_path`
For DIA-NN, the default user-facing output is intentionally merged into a single analysis table instead of exposing the full generic feature metadata file.

## Support policy

Recognition is broader than deep analysis support.

- Broad recognition coverage:
  - DIA-NN
  - FragPipe
  - Mascot
  - MaxQuant
  - PEAKS
  - Proteome Discoverer
  - Spectronaut
  - Skyline
  - Other
- Deepest validated reporting path:
  - DIA-NN
  - internal canonical package

This lets the project grow horizontally at the recognition/extraction layer without pretending that every software family has the same downstream maturity.

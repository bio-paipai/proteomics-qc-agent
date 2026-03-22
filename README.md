# proteomics-qc-agent

`proteomics-qc-agent` is a proteomics preprocessing and qualitative QC toolkit built around a new pipeline shape:

`recognition -> knowledge -> raw bundle -> analysis view -> initial QC -> preprocessing -> final analysis`

It can quickly recognize common export families such as `DIA-NN`, `FragPipe`, `Mascot`, `MaxQuant`, `PEAKS`, `Proteome Discoverer`, `Spectronaut`, and `Skyline`. The deepest end-to-end coverage is still centered on `label-free DIA` and especially `DIA-NN`, but the system now preserves much richer raw semantics before deriving an analysis matrix.

## Why this repo

- Recognition-first: identify the export family before parsing deeply
- Research-oriented: keep more of the original protein-level context instead of immediately collapsing to a thin matrix
- Traceable: separate software knowledge, raw extraction, analysis view, preprocessing plan, and final QC report
- Agent-friendly: JSON summaries, stable user-facing outputs by default, and detailed audit artifacts when needed
- Conversation-ready: a persistent chat layer now sits on top of the pipeline for natural-language workflow control

## Current workflow

```mermaid
flowchart LR
  A["Input file or folder"] --> B["Recognition"]
  B --> C["Software knowledge profile"]
  C --> D["SoftwareRawBundle"]
  D --> E["AnalysisMatrixView"]
  E --> F["Initial QC"]
  F --> G["Preprocessing plan"]
  G --> H["Preprocessing"]
  H --> I["M01 qualitative QC"]
  I --> J["Figures + tables + JSON reports"]
```

## What the pipeline does

1. Recognizes the most likely software family from filename, table structure, and column signatures.
2. Loads a built-in software knowledge profile with recommended expression columns, feature fields, flags, and risk notes.
3. Extracts a `SoftwareRawBundle` that preserves:
   - expression-column candidates
   - feature metadata
   - sample metadata
   - value semantics
   - provenance
4. Derives an `AnalysisMatrixView` without overwriting the raw bundle.
5. Runs `initial QC` so the user can see missingness, intensity distribution, sample relationships, and risk notes before formal preprocessing.
6. Builds a study-design-aware preprocessing decision, then resolves an effective plan from conservative defaults plus any runtime overrides.
7. Runs only the preprocessing steps that are appropriate for the inferred study design, then proceeds to M01 qualitative QC.

## Support boundaries

The repository now has two different support layers:

- Recognition support:
  - `DIA-NN`
  - `FragPipe`
  - `Mascot`
  - `MaxQuant`
  - `PEAKS`
  - `Proteome Discoverer`
  - `Spectronaut`
  - `Skyline`
  - `Other`
- Deepest validated path:
  - `DIA-NN`
  - internal `canonical package v2`

Other recognized formats already go through knowledge loading and raw semantic extraction. DIA-NN remains the most fully exercised path for M01 reporting and regression coverage.

## Quick start

Install:

```bash
pip install proteomics-qc-agent
```

For MCP support:

```bash
pip install "proteomics-qc-agent[mcp]"
```

### Natural-language workflow entrypoints

Run one conversation turn against a DIA export:

```bash
pqc chat \
  --message "帮我做完整 QC" \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/chat_demo
```

Scan a workspace and let the system suggest the most likely main input:

```bash
pqc chat \
  --message "scan this folder and prepare the DIA workflow" \
  --workspace ./data/software/cases/DIA-NN \
  --output ./output/chat_workspace
```

Continue a persistent session locally:

```bash
pqc repl \
  --workspace ./data/software/cases/DIA-NN \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/chat_session
```

Inspect the saved session state:

```bash
pqc session-show --output ./output/chat_session
```

The conversation session is stored under:

```text
output/<run>/.pqc_session/session.json
```

Run the bundled demo:

```bash
pqc demo --output ./output/demo
```

Inspect an input and see how it is classified:

```bash
pqc inspect-input --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv
```

`pqc run` and `pqc preprocess` use `--input-mode auto` by default. Pass an explicit mode only when you want to override recognition.

Run the full pipeline on the bundled DIA-NN fixture:

```bash
pqc run \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_demo
```

Run preprocessing only:

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_preprocess
```

Run preprocessing without metadata:

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --output ./output/no_meta_preview
```

That path still produces an `initial QC`-aware preprocessing report and analysis-ready outputs, but skips metadata-dependent interpretation.

## Python API

Natural-language orchestration:

```python
from proteomics_qc import run_conversation_turn

result = run_conversation_turn(
    message="帮我先识别这个 DIA 结果，再做完整 QC",
    input_path="./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv",
    meta_path="./data/software/meta/sample_info_demo.csv",
    output_dir="./output/chat_demo",
)

print(result.to_dict()["assistant_message"])
print(result.to_dict()["artifacts"])
```

Direct analysis API:

```python
from proteomics_qc import M01Config, QualitativeAnalysis

analysis = QualitativeAnalysis.from_raw(
    "./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv",
    "./data/software/meta/sample_info_demo.csv",
    config=M01Config(output_dir="./output/demo"),
)

print(analysis.initial_qc.to_dict()["warnings"])
print(analysis.preprocessing_plan.to_dict())

report = analysis.run_all()
print(report.to_dict()["qc_flags"])
```

Round-trip through the internal canonical package:

```python
analysis = QualitativeAnalysis.from_raw(
    "./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv",
    "./data/software/meta/sample_info_demo.csv",
)

analysis.canonical.save_package("./output/canonical_package")

reloaded = QualitativeAnalysis.from_canonical(
    "./output/canonical_package",
    "./data/software/meta/sample_info_demo.csv",
)
```

## Inputs and outputs

### Raw recognition coverage

- `DIA-NN report.pg_matrix.tsv`-style wide matrices
- `MaxQuant` protein-group style tables
- `FragPipe` protein tables
- `Mascot` protein exports
- `PEAKS` protein exports
- `Proteome Discoverer` abundance tables
- `Spectronaut` protein-group reports
- `Skyline` long-form reports that can be pivoted by replicate

### Internal package input

- canonical package directory
- `canonical_manifest.json`

### Typical outputs under `output/`

Default mode writes a smaller, user-facing result set:

```text
results/
  diann_analysis_table.csv
  sample_metadata.csv
tables/
  M00_pca_coordinates.csv
  M00_sample_correlation_matrix.csv
  M00_sample_identification_counts.csv
figures/
  M00A_pca_preview.png
  M00B_sample_correlation.png
  M00C_missingness_overview.png
  M00D_intensity_distribution.png
  M01A_identification_barplot.png
  M01B_dynamic_range.png
  M01C_cumulative_identification.png
  M01D_venn_upset.png
reports/
  preprocessing_report.json
  analysis_report.json
.pqc_session/
  session.json
```

For DIA-NN, `diann_analysis_table.csv` merges the core feature annotations and the analysis-ready abundance matrix into one user-facing table. Other software families can still fall back to the generic split-table export until their dedicated exporters are added.
The default `tables/` exports give users the numeric counterpart of the M00 previews: PCA coordinates, the sample-correlation matrix, and per-sample identified-feature counts with missingness and median intensity summaries.

If you also want raw bundle summaries, canonical package files, and step-by-step audit artifacts, add:

```bash
--output-mode audit
```

Audit mode additionally writes:

```text
intermediate/
  canonical_package/
  raw_bundle_summary.json
  analysis_view_summary.json
  M01_preprocessed_matrix.csv
tables/
  M01_batch_qc_stats.csv
reports/
  M00_initial_qc.json
  M01_preprocessing_report.json
  M01_qc_report.json
```

When you use the conversation layer, returned JSON also includes:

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

## What is not in scope

- Differential expression, enrichment, or downstream biology modules
- Automatic black-box preprocessing decisions without traceability
- Proprietary project/session containers as first-class built-in inputs
- Treating every vendor export as equally mature as the DIA-NN path

## Repository layout

```text
src/proteomics_qc/recognition/  software-family recognition
src/proteomics_qc/knowledge/    software knowledge profiles
src/proteomics_qc/extraction/   raw semantic extraction
src/proteomics_qc/views/        analysis view derivation
src/proteomics_qc/exporters/    software-specific user-facing outputs
src/proteomics_qc/qc/           initial QC analyzers and orchestration
src/proteomics_qc/m01/          final QC analyzers, figures, and tables
src/proteomics_qc/conversation/ persistent conversation parser, session, workspace, orchestration
src/proteomics_qc/              preprocessing, reporting, CLI, MCP wrapper
src/proteomics_qc/stats.py      legacy compatibility shim for m01 stats imports
src/proteomics_qc/plots.py      legacy compatibility shim for m01 plotting imports
data/software/cases/            public example exports with provenance
data/software/meta/             public demo metadata
tests/assets/                   test-only fixture exports across supported families
tests/                          automated coverage
docs/                           architecture, quickstart, specs, rules
```

## Documentation

- Chinese companion README: [README.zh-CN.md](README.zh-CN.md)
- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Development playbook (CN): [docs/DEVELOPMENT_PLAYBOOK.zh-CN.md](docs/DEVELOPMENT_PLAYBOOK.zh-CN.md)
- Knowledge base: [docs/KNOWLEDGE_BASE.md](docs/KNOWLEDGE_BASE.md)
- Quickstart: [docs/QUICKSTART.md](docs/QUICKSTART.md)
- Input specs: [docs/INPUT_SPECS.md](docs/INPUT_SPECS.md)
- Adapter mapping: [docs/ADAPTER_MAPPING.md](docs/ADAPTER_MAPPING.md)
- Hot-update rules: [docs/HOT_UPDATE_RULES.md](docs/HOT_UPDATE_RULES.md)
- Recognition pipeline (CN): [docs/RECOGNITION_PIPELINE.zh-CN.md](docs/RECOGNITION_PIPELINE.zh-CN.md)

## Development

Run tests locally:

```bash
cd proteomics-qc-agent
PYTHONPATH=src python -m unittest -v
```

## License

MIT

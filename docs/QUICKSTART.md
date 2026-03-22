# Quickstart

## Install

```bash
pip install proteomics-qc-agent
```

For MCP support:

```bash
pip install "proteomics-qc-agent[mcp]"
```

## 1. Start with the conversation layer

Single-turn natural-language workflow:

```bash
pqc chat \
  --message "帮我做完整 QC" \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/chat_demo
```

Workspace-first workflow:

```bash
pqc chat \
  --message "scan this folder and prepare the DIA workflow" \
  --workspace ./data/software/cases/DIA-NN \
  --output ./output/chat_workspace
```

Persistent local conversation:

```bash
pqc repl \
  --workspace ./data/software/cases/DIA-NN \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/chat_session
```

Show the saved session:

```bash
pqc session-show --output ./output/chat_session
```

The session file lives at `output/<run>/.pqc_session/session.json`.

## 2. Inspect an input directly

```bash
pqc inspect-input --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv
```

This step uses the recognition subsystem and does not run full preprocessing.

## 3. Run the full DIA-NN path directly

```bash
pqc run \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_demo
```

## 4. Run preprocessing only

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_preprocess
```

## 5. Run without metadata

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --output ./output/no_meta_preview
```

That path still writes:

- `results/diann_analysis_table.csv`
- `tables/M00_pca_coordinates.csv`
- `tables/M00_sample_correlation_matrix.csv`
- `tables/M00_sample_identification_counts.csv`
- `figures/M00A_pca_preview.png`
- `figures/M00B_sample_correlation.png`
- `figures/M00C_missingness_overview.png`
- `figures/M00D_intensity_distribution.png`
- `reports/preprocessing_report.json`

If you also want detailed audit artifacts, rerun with:

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --output ./output/no_meta_preview_audit \
  --output-mode audit
```

## 6. Run the bundled demo

```bash
pqc demo --output ./output/demo
```

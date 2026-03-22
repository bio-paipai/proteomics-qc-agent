# Quickstart

## Install

```bash
pip install proteomics-qc-agent
```

For MCP support:

```bash
pip install "proteomics-qc-agent[mcp]"
```

## 1. Inspect an input

```bash
pqc inspect-input --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv
```

This step uses the recognition subsystem and does not run full preprocessing.

## 2. Run the full DIA-NN path

```bash
pqc run \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_demo
```

## 3. Run preprocessing only

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_preprocess
```

## 4. Run without metadata

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --output ./output/no_meta_preview
```

That path still writes:

- `results/diann_analysis_table.csv`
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

## 5. Run the bundled demo

```bash
pqc demo --output ./output/demo
```

# Hot-Update Rules

`proteomics-qc-agent` now separates three concerns:

- `recognition`: software-family classification
- `knowledge`: built-in software advice
- `rules`: low-level parsing overrides for rule-driven imports

The hot-update rule system is still available, but it is no longer the whole recognition story.

## What is built in

Built-in parser rules are shipped in:

- `src/proteomics_qc/resources/rules/builtin_output_rules.yaml`

The rule-driven adapter layer is currently deepest for:

- `diann`
- `canonical`

Recognition coverage is broader than rule-driven parsing coverage.

## What can be hot-updated

User rules are loaded automatically from:

- `./data/software/rules`
- `./data/software/rules/user`

You can also provide an extra directory at runtime:

```bash
pqc inspect-input --input ./custom_export.tsv --rule-dir ./extra_rules
```

## CLI workflow

Inspect a known export:

```bash
pqc inspect-input --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv
```

Draft a rule interactively for an unknown export:

```bash
pqc inspect-input --input ./unknown_export.tsv --interactive
```

Save the drafted rule to a custom file:

```bash
pqc inspect-input \
  --input ./unknown_export.tsv \
  --interactive \
  --save-rule ./data/software/rules/user/diann_local.yaml
```

Run the full pipeline with a user-defined mode:

```bash
pqc run \
  --input ./unknown_export.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --input-mode diann_local \
  --output ./output/diann_local
```

## Python workflow

```python
from proteomics_qc import M01Config, QualitativeAnalysis

config = M01Config(
    input_mode="diann_local",
    rule_search_paths=("./data/software/rules/user",),
    output_dir="./output/diann_local",
)

analysis = QualitativeAnalysis.from_raw(
    "./unknown_export.tsv",
    "./data/software/meta/sample_info_demo.csv",
    config=config,
)
```

## Rule fields

The most useful fields are:

- `input_mode`
- `source_engine`
- `support_tier`
- `description`
- `file_hints`
- `identifier_candidates`
- `accession_candidates`
- `gene_symbol_candidates`
- `description_candidates`
- `protein_group_candidates`
- `contaminant_flag_candidates`
- `decoy_flag_candidates`
- `reverse_flag_candidates`
- `peptide_count_candidates`
- `unique_peptide_count_candidates`
- `psm_count_candidates`
- `q_value_candidates`
- `pep_candidates`
- `confidence_candidates`
- `preferred_prefixes`
- `value_scale`
- `value_normalization_state`
- `value_label_hints`
- `explicit_sample_columns`
- `required_columns`
- `archive_member_hints`
- `header_contains_all`
- `skip_rows`
- `notes`

## Recognition fallback

If an export cannot be recognized, `pqc inspect-input` returns a structured payload with:

- raw preview lines
- inferred columns and candidate families
- confidence and reasons
- a ready-to-use `llm_handoff_prompt`

That prompt is designed to help an LLM reason about the software family or prepare a parsing rule. The intended loop is:

1. run `inspect-input`
2. inspect the ranked candidates and confidence
3. if needed, send `llm_handoff_prompt` to your LLM
4. if a custom parse rule is needed, save the generated YAML to `data/software/rules/user/`
5. re-run `inspect-input` or `pqc run`

## Intermediate outputs

With the default output mode, the pipeline writes user-facing results such as:

- `results/diann_analysis_table.csv`
- `results/sample_metadata.csv`
- `reports/preprocessing_report.json`

If you run with `--output-mode audit`, it additionally writes a v2 canonical package under `output/intermediate/canonical_package/`:

- `canonical_assay_matrix.csv`
- `canonical_feature_metadata.csv`
- `canonical_sample_metadata.csv`
- `canonical_provenance.json`
- `canonical_manifest.json`

Audit mode also writes:

- `intermediate/raw_bundle_summary.json`
- `intermediate/analysis_view_summary.json`
- `reports/M00_initial_qc.json`

## Complex formats

This mechanism is especially useful when:

- the file header is not on the first row
- the file is a multi-section CSV/TSV report
- the data is packed inside a zip archive
- the export mixes peptide- and protein-level blocks

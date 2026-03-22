# Input Specs

## Recognition coverage

The recognition layer can classify these software families:

- `diann`
- `fragpipe`
- `mascot`
- `maxquant`
- `peaks`
- `proteomediscoverer`
- `spectronaut`
- `skyline`
- `other`

## Accepted internal input modes

- `canonical`

## Metadata requirements

Metadata is optional for the initial pipeline stages.

If metadata is supplied, it must be a CSV with:

- `sample_id`
- `group`

Recommended:

- `batch`

If metadata is missing:

- recognition still runs
- knowledge loading still runs
- raw bundle and analysis view are still produced
- `initial QC` still runs
- group-aware interpretation is limited

## Canonical input

### Recommended v2 canonical package

- `canonical_assay_matrix.csv`
- `canonical_feature_metadata.csv`
- `canonical_sample_metadata.csv`
- `canonical_provenance.json`
- `canonical_manifest.json`

The package preserves archival assay values, feature metadata, sample metadata, value semantics, and provenance.

## Output modes from the new flow

Default mode writes:

- `results/diann_analysis_table.csv`
- `results/sample_metadata.csv`
- `reports/preprocessing_report.json`
- `reports/analysis_report.json`

Audit mode additionally writes:

- `intermediate/raw_bundle_summary.json`
- `intermediate/analysis_view_summary.json`
- `reports/M00_initial_qc.json`

## Direct raw inputs

Currently recognized raw examples include:

- DIA-NN protein-group matrix
- MaxQuant protein-group export
- FragPipe protein table
- Mascot protein export
- PEAKS protein export
- Proteome Discoverer abundance table
- Spectronaut protein-group report
- Skyline long-form report

Examples of unsupported direct inputs:

- Proprietary project databases or session files
- Multi-section reports that cannot be interpreted as a protein-level quantitative table

# Adapter Mapping

## Recognition families

- `diann`
- `fragpipe`
- `mascot`
- `maxquant`
- `peaks`
- `proteomediscoverer`
- `spectronaut`
- `skyline`
- `other`

## Raw semantic extraction

The modern pipeline no longer jumps directly from recognition to a thin canonical matrix.

Instead it goes through:

1. `RecognitionResult`
2. `SoftwareKnowledgeProfile`
3. `SoftwareRawBundle`
4. `AnalysisMatrixView`

### DIA-NN extraction

Typical fields:

- identifier: `Protein.Group`
- accession: `Protein.Ids`
- gene: `Genes`
- expression columns: numeric sample columns from the wide protein-group matrix

### Canonical compatibility

The internal canonical package is still supported as a compatibility layer and can be reloaded into the new pipeline.

## Internal package adapter

- `canonical`: package directory or `canonical_manifest.json` produced by this project

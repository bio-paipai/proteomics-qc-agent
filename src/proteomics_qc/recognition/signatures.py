from __future__ import annotations

from .models import SoftwareSignature


SOFTWARE_SIGNATURES: tuple[SoftwareSignature, ...] = (
    SoftwareSignature(
        software_id="diann",
        display_name="DIA-NN",
        parser_supported=True,
        filename_hints=("pg_matrix", "diann"),
        strong_column_groups=(
            ("Protein.Group",),
            ("Protein.Ids", "Protein IDs"),
        ),
        optional_column_groups=(
            ("Genes", "Gene names"),
            ("Q.Value", "Q.Value.Global", "Global.Q.Value"),
        ),
        sample_prefixes=(),
        min_strong_matches=1,
        notes=("Typical protein-group matrix export from DIA-NN.",),
    ),
    SoftwareSignature(
        software_id="maxquant",
        display_name="MaxQuant",
        parser_supported=True,
        filename_hints=("proteingroups", "maxquant"),
        strong_column_groups=(
            ("Protein IDs", "Majority protein IDs"),
            ("LFQ intensity", "Intensity"),
        ),
        optional_column_groups=(
            ("Gene names",),
            ("Potential contaminant",),
            ("Reverse",),
        ),
        sample_prefixes=("LFQ intensity", "Intensity"),
        min_strong_matches=2,
    ),
    SoftwareSignature(
        software_id="fragpipe",
        display_name="FragPipe",
        parser_supported=True,
        filename_hints=("fragpipe", "msfragger", "combined_protein"),
        strong_column_groups=(
            ("Protein ID", "Protein IDs"),
            ("MaxLFQ Intensity", "Intensity", "Area"),
        ),
        optional_column_groups=(
            ("Gene", "Gene Name", "Gene Names"),
            ("Peptides",),
            ("Unique Peptides",),
        ),
        sample_prefixes=("MaxLFQ Intensity", "Intensity", "Area"),
        min_strong_matches=2,
    ),
    SoftwareSignature(
        software_id="mascot",
        display_name="Mascot",
        parser_supported=True,
        filename_hints=("mascot",),
        strong_column_groups=(
            ("prot_acc",),
            ("prot_desc",),
            ("ion_score", "pep_exp_zq"),
        ),
        optional_column_groups=(
            ("Gene",),
            ("Area", "Abundance", "Intensity"),
        ),
        sample_prefixes=("Area", "Abundance", "Intensity"),
        min_strong_matches=2,
    ),
    SoftwareSignature(
        software_id="peaks",
        display_name="PEAKS",
        parser_supported=True,
        filename_hints=("peaks", "proteins"),
        strong_column_groups=(
            ("Accession", "Protein Accession"),
            ("Area", "Abundance"),
        ),
        optional_column_groups=(
            ("Gene", "Gene Name"),
            ("#Peptides", "Peptides"),
            ("Description",),
        ),
        sample_prefixes=("Area", "Abundance"),
        min_strong_matches=2,
    ),
    SoftwareSignature(
        software_id="proteomediscoverer",
        display_name="ProteomeDiscoverer",
        parser_supported=True,
        filename_hints=("proteome", "discoverer", "pd"),
        strong_column_groups=(
            ("Accession", "Accessions", "Master Protein Accessions"),
            ("Abundance", "Abundances", "Normalized Abundance"),
        ),
        optional_column_groups=(
            ("Gene Symbol", "Gene ID"),
            ("Description", "Protein Description"),
            ("# PSMs", "PSMs"),
        ),
        sample_prefixes=("Abundance", "Abundances", "Normalized Abundance"),
        min_strong_matches=2,
    ),
    SoftwareSignature(
        software_id="spectronaut",
        display_name="Spectronaut",
        parser_supported=True,
        filename_hints=("spectronaut", "report"),
        strong_column_groups=(
            ("PG.ProteinGroups",),
            ("PG.Genes",),
        ),
        optional_column_groups=(
            ("PG.Qvalue", "PG.GlobalQvalue"),
            ("PG.Quantity",),
        ),
        sample_prefixes=("PG.Quantity", "PG.MaxLFQ", "Quantity"),
        min_strong_matches=2,
    ),
    SoftwareSignature(
        software_id="skyline",
        display_name="Skyline",
        parser_supported=True,
        filename_hints=("skyline", "report", "documentgrid"),
        strong_column_groups=(
            ("Replicate",),
            ("Protein Name",),
            ("Peptide Sequence", "Peptide Modified Sequence"),
        ),
        optional_column_groups=(
            ("File Name",),
            ("Area", "Total Area", "Total Area Fragment"),
            ("Protein Description",),
        ),
        sample_prefixes=("Area", "Total Area"),
        min_strong_matches=2,
        min_numeric_columns=1,
    ),
)

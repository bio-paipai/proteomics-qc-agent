# Benchmark Notes

v0.1.0 does not claim analytical superiority over established proteomics suites. The benchmark goal for launch is:

- recognition works on bundled fixtures across supported software families
- raw bundle extraction, analysis view derivation, preprocessing, and QC complete in seconds on small exported tables
- users get figures and JSON reports from one command or one MCP call

Future benchmarks should compare:

- runtime on 100, 500, and 1000 sample exports across recognition, extraction, preprocessing, and reporting stages
- output agreement against manually curated QC tables
- robustness across export variants from the same search engine

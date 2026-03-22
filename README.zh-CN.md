# proteomics-qc-agent

`proteomics-qc-agent` 现在采用一条更清晰的新主链：

`识别 -> 软件知识库 -> raw bundle -> analysis view -> 初步 QC -> 预处理 -> 正式分析`

它可以先快速识别常见导出家族，例如 `DIA-NN`、`FragPipe`、`Mascot`、`MaxQuant`、`PEAKS`、`Proteome Discoverer`、`Spectronaut`、`Skyline`，再进入更保真的原始语义提取流程。当前最完整、回归测试最充分的仍然是面向 `label-free DIA` 的 `DIA-NN` 主链。

## 项目定位

- 先识别软件类型，再做深度解析
- 先保留原始语义，再派生分析矩阵，不再一开始就压成瘦矩阵
- 把“软件知识建议”“初步 QC”“用户预处理决策”“正式分析”拆开
- 输出对 Agent 友好：默认给出简洁结果，需要时再追加审计级中间文件，仍保留 CLI、Python API、MCP
- 现在也支持持久会话层：可以通过自然语言驱动整理输入、预处理和 QC

## 当前流程

```mermaid
flowchart LR
  A["输入文件或文件夹"] --> B["软件识别"]
  B --> C["软件知识库"]
  C --> D["SoftwareRawBundle"]
  D --> E["AnalysisMatrixView"]
  E --> F["初步 QC"]
  F --> G["PreprocessingDecision / EffectivePlan"]
  G --> H["预处理"]
  H --> I["M01 定性质控"]
  I --> J["图表 + 表格 + JSON 报告"]
```

## 当前能力

1. 根据文件名、列结构和数值分布识别软件家族。
2. 加载该软件的知识 profile，提供推荐表达量列、推荐标记字段、推荐默认过滤项和风险提醒。
3. 构建 `SoftwareRawBundle`，尽量保留：
   - 表达量候选列
   - feature metadata
   - sample metadata
   - value semantics
   - provenance
4. 从 raw bundle 派生 `AnalysisMatrixView`，而不是覆盖原始归档对象。
5. 先输出 `初步 QC`，用来预览缺失模式、样本关系和潜在异常样本，再进入正式预处理和 M01 报告。

## 支持边界

当前有两层支持：

- 识别层支持：
  - `DIA-NN`
  - `FragPipe`
  - `Mascot`
  - `MaxQuant`
  - `PEAKS`
  - `Proteome Discoverer`
  - `Spectronaut`
  - `Skyline`
  - `Other`
- 最深的端到端验证路径：
  - `DIA-NN`
  - 内部 `canonical package v2`

也就是说，其他软件现在已经能进入识别、知识加载和 raw bundle 提取；但最成熟、测试最充分的正式 M01 主链仍然以 `DIA-NN` 为中心。

## 快速开始

安装：

```bash
pip install proteomics-qc-agent
```

如果要启用 MCP：

```bash
pip install "proteomics-qc-agent[mcp]"
```

### 会话式入口

单轮自然语言驱动完整 QC：

```bash
pqc chat \
  --message "帮我做完整 QC" \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/chat_demo
```

先扫描目录，再让系统推荐主输入：

```bash
pqc chat \
  --message "扫描这个目录，准备 DIA 工作流" \
  --workspace ./data/software/cases/DIA-NN \
  --output ./output/chat_workspace
```

进入本地连续会话：

```bash
pqc repl \
  --workspace ./data/software/cases/DIA-NN \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/chat_session
```

查看当前 session：

```bash
pqc session-show --output ./output/chat_session
```

会话状态默认保存到：

```text
output/<run>/.pqc_session/session.json
```

运行内置 demo：

```bash
pqc demo --output ./output/demo
```

查看输入识别结果：

```bash
pqc inspect-input --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv
```

`pqc run` 和 `pqc preprocess` 现在默认使用 `--input-mode auto`。只有在你想强制指定解析模式时才需要手动传入 `--input-mode`。

运行完整 DIA-NN 示例：

```bash
pqc run \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_demo
```

只做预处理：

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --output ./output/diann_preprocess
```

没有 metadata 时先做初步 QC：

```bash
pqc preprocess \
  --input ./data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --output ./output/no_meta_preview
```

这条路径仍然会输出带 `initial QC` 的预处理报告和分析矩阵，但不会假装做依赖分组信息的解释。

## Python API

自然语言会话编排：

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

直接分析 API：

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

也支持从内部 canonical package 回读：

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

## 输入与输出

### 原始识别覆盖

- `DIA-NN report.pg_matrix.tsv` 风格宽表
- `MaxQuant` protein-group 风格导出
- `FragPipe` protein 表
- `Mascot` protein 导出
- `PEAKS` protein 导出
- `Proteome Discoverer` abundance 表
- `Spectronaut` protein-group report
- `Skyline` 这类可按 replicate pivot 的长表

### 内部输入

- canonical package 目录
- `canonical_manifest.json`

### 典型输出结构

默认模式会写出更简洁、面向科研使用者的结果：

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

对 `DIA-NN` 来说，`diann_analysis_table.csv` 会把核心 feature 注释和分析矩阵合并成一个主表。其他软件在专属 exporter 补齐前，仍可继续回退到通用拆分输出。
默认模式下新增的 `tables/` 会给出 M00 预览图对应的数值表：PCA 坐标、样本相关性矩阵，以及每个样本的鉴定数量/缺失比例/中位强度摘要。

如果你需要完整的 raw bundle、canonical package 和逐步审计产物，可以加：

```bash
--output-mode audit
```

审计模式会额外写出：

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

如果你走的是会话层，返回 JSON 还会额外包含：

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

## 当前不做的事情

- 差异分析、富集分析等下游生物学模块
- 不可追溯的黑箱自动预处理决策
- 把专有 project/session 容器当作内置一等输入
- 把所有厂商软件都宣称为和 DIA-NN 一样成熟

## 仓库结构

```text
src/proteomics_qc/recognition/  软件识别
src/proteomics_qc/knowledge/    软件知识库
src/proteomics_qc/extraction/   原始语义提取
src/proteomics_qc/views/        分析视图派生
src/proteomics_qc/exporters/    软件特有的默认交付输出
src/proteomics_qc/qc/           初步 QC 分析模块与编排
src/proteomics_qc/m01/          M01 正式 QC 分析、作图与导表
src/proteomics_qc/conversation/ 持久会话解析、session、workspace 与工作流编排
src/proteomics_qc/              预处理、报告、CLI、MCP wrapper
src/proteomics_qc/stats.py      M01 统计兼容转发层
src/proteomics_qc/plots.py      M01 作图兼容转发层
data/software/cases/            带来源说明的公开示例
data/software/meta/             公共 demo metadata
tests/assets/                   仅用于测试的夹具输入
tests/                          自动化测试
docs/                           架构、快速开始、规格与规则说明
```

## 文档

- [英文 README](README.md)
- [架构说明](docs/ARCHITECTURE.md)
- [开发工作手册](docs/DEVELOPMENT_PLAYBOOK.zh-CN.md)
- [知识库说明](docs/KNOWLEDGE_BASE.md)
- [Quickstart](docs/QUICKSTART.md)
- [输入规格](docs/INPUT_SPECS.md)
- [Adapter 映射](docs/ADAPTER_MAPPING.md)
- [规则热更新](docs/HOT_UPDATE_RULES.md)
- [识别流程说明](docs/RECOGNITION_PIPELINE.zh-CN.md)

## 开发

本地运行测试：

```bash
cd proteomics-qc-agent
PYTHONPATH=src python -m unittest -v
```

## License

MIT

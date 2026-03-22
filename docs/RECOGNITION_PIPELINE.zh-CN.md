# 识别线路与新主链

## 现在的主链

`input -> recognition -> knowledge -> raw bundle -> analysis view -> initial QC -> preprocessing -> final analysis`

识别已经不再等同于“规则匹配后立刻转 canonical”。现在它只是整条主链的第一层。

## 分层职责

1. `recognition/`
   负责软件家族识别，输出 `matched / uncertain / unmatched`、候选排序、置信度、是否需要用户确认。
2. `knowledge/`
   负责加载软件知识库，提供推荐表达量列、推荐标记字段、推荐默认过滤项和风险提醒。
3. `extraction/`
   负责构建 `SoftwareRawBundle`，尽量完整保留原始语义，而不是马上压成瘦矩阵。
4. `views/`
   负责从 `SoftwareRawBundle` 派生 `AnalysisMatrixView`，供初步 QC 和预处理使用。
5. `qc/`
   负责 `initial QC`，给用户提供预处理前的决策依据。当前已按分析类型拆分为 `pca.py / correlation.py / missingness.py / identification.py`，`initial.py` 只负责编排。
6. `preprocessing/core`
   负责正式预处理和 M01 报告。

## recognition 内部结构

`recognition/` 目录当前拆成：

- `preview.py`
  负责轻量读取预览，不整表深读。
- `signatures.py`
  负责定义各软件的识别签名。
- `classifier.py`
  负责把文件名、列结构、样本列模式等信号整合成候选打分。
- `fallback.py`
  负责在 `uncertain / unmatched` 时生成 `llm_handoff_prompt`。
- `models.py`
  定义识别结果对象。

## 当前识别覆盖

当前可以识别：

- `DIA-NN`
- `FragPipe`
- `Mascot`
- `MaxQuant`
- `PEAKS`
- `Proteome Discoverer`
- `Spectronaut`
- `Skyline`
- `Other`

这里要注意：

- `识别支持` 不等于 `所有软件都已经和 DIA-NN 一样成熟`
- 当前最完整、回归测试最充分的端到端路径仍然是 `DIA-NN`

## 规则层现在的位置

规则系统仍然存在，但它的角色已经收缩为：

- 支持 rule-driven import
- 支持特殊 header / zip / xlsx / skip_rows 读取
- 支持用户自定义解析规则热更新

也就是说：

- `recognition` 负责先判断“这是什么软件”
- `rules` 负责在需要时帮助“这个文件怎么读”

它们不再是同一层概念。

## 规则来源优先级

低到高：

1. 内置规则 `src/proteomics_qc/resources/rules/builtin_output_rules.yaml`
2. 默认规则目录 `data/software/rules`
3. 默认用户规则目录 `data/software/rules/user`
4. 运行时传入的 `extra_rule_dirs` / `--rule-dir`

后加载的同名 `input_mode` 会覆盖先加载的规则。

## 失败兜底

当 recognition 不能稳定确认时：

1. 返回 `uncertain` 或 `unmatched`
2. 给出候选软件排序和理由
3. 输出 `llm_handoff_prompt`
4. 必要时再走用户规则或人工确认

这比旧的“要么匹配成功，要么直接写规则”更适合当前的多软件识别场景。

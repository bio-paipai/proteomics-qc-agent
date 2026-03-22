# 开发工作手册

## 目标

这份文档用于约束后续开发顺序、减少重复劳动、避免不同层之间互相打架。

它不是用户文档，而是仓库内部的开发共识。后续任何较大的改动，都应先对照本手册判断：

- 这次改动属于哪一层
- 哪些文件应该改
- 哪些文件不应该碰
- 需要同步哪些测试和文档

当前项目的第一目标不是“支持更多软件名”，而是：

1. 保持 `DIA-NN` 主链稳定
2. 让识别、知识库、提取、预处理决策、输出之间语义一致
3. 让默认输出更符合科研使用场景

## 当前唯一主链

当前项目的主链固定为：

`recognition -> knowledge -> extraction -> views -> initial QC -> preprocessing decision -> preprocessing -> M01 final QC -> exporter`

对应模块：

- `src/proteomics_qc/recognition/`
- `src/proteomics_qc/knowledge/`
- `src/proteomics_qc/extraction/`
- `src/proteomics_qc/views/`
- `src/proteomics_qc/qc/`
- `src/proteomics_qc/m01/`
- `src/proteomics_qc/preprocessing_decision.py`
- `src/proteomics_qc/preprocessing.py`
- `src/proteomics_qc/stats.py`（兼容转发层）
- `src/proteomics_qc/plots.py`（兼容转发层）
- `src/proteomics_qc/exporters/`
- `src/proteomics_qc/core.py`

任何新需求，都必须先映射到这条主链中的某一层，不允许直接跨层硬改。

## 各层职责

### 1. Recognition

职责：

- 判断输入属于哪类软件
- 返回 `matched / uncertain / unmatched`
- 只做识别，不做深解析

不要在这一层做：

- canonical 生成
- feature metadata 抽取
- preprocessing 判断

### 2. Knowledge

职责：

- 定义软件知识 profile
- 定义表达量列优先级
- 定义注释字段映射提示
- 定义科研建议和 caution
- 定义研究设计 hint 与约束

不要在这一层做：

- 直接执行过滤
- 直接执行标准化
- 直接改矩阵

知识库负责“建议与约束”，不负责“最后拍板执行”。

### 3. Extraction

职责：

- 从原始文件构建 `SoftwareRawBundle`
- 尽量保留原始语义
- 不过早删信息

必须遵守：

- 不默认物理删除 contaminant / reverse / decoy
- 不把 description 填进 gene symbol
- 不混合不同表达量语义的列

### 4. Views

职责：

- 从 `SoftwareRawBundle` 派生 `AnalysisMatrixView`
- 为后续初步 QC 和预处理提供分析视图

必须遵守：

- `preferred_expression_columns` 和 `fallback_expression_columns` 是互斥层级，不是并集
- 视图可简化，但不能篡改 raw bundle

### 5. Initial QC

职责：

- 做预处理前科研预览
- 帮助用户决定后续是否需要过滤、变换、标准化

当前代码结构要求按分析类型拆分，不要重新合并回单文件：

- `src/proteomics_qc/qc/pca.py`
- `src/proteomics_qc/qc/correlation.py`
- `src/proteomics_qc/qc/missingness.py`
- `src/proteomics_qc/qc/identification.py`
- `src/proteomics_qc/qc/common.py`
- `src/proteomics_qc/qc/initial.py` 只负责编排

当前默认包含：

- 输入概况
- 缺失概览
- 强度分布
- PCA
- 样本相关性

不要在这一层做：

- 正式 M01 结论
- 强制样本剔除
- 自动批次校正
- 把 PCA / 相关性 / 缺失值 / 鉴定数量逻辑重新揉回一个大文件

### 6. Preprocessing Decision

职责：

- 推断研究设计
- 把软件知识和数据状态转成高层决策建议
- 输出 `PreprocessingDecision`
- 再解析成 `ResolvedPreprocessingPlan`

必须遵守：

- 研究设计优先，软件知识辅助
- 无 metadata 时默认最小预处理
- `decoy` 是最安全的自动 flag
- `contaminant / reverse` 默认只能推荐，不能偷偷自动执行

### 7. Preprocessing

职责：

- 只执行 `ResolvedPreprocessingPlan` 允许的动作
- 记录 effective steps 和 skipped steps

不要在这一层做：

- 推翻决策层
- 静默增加额外步骤
- 通过修改共享 config 间接驱动行为

### 8. Final QC 与 Exporter

职责：

- 生成正式 QC 图和报告
- 导出用户可理解的默认结果

必须遵守：

- `default` 输出面向科研用户
- `audit` 输出面向追溯与排错
- 内部统一结构不能直接等同于用户交付格式

## 当前开发优先级

后续任务一律按下面顺序推进，避免同时在多层乱改。

### P0：保持 DIA-NN 主链稳定

优先保障：

- 目录输入和文件输入都能稳定识别
- `SoftwareRawBundle` 与 `AnalysisMatrixView` 语义正确
- 预处理决策与真实执行一致
- 默认输出简洁且可读

### P1：修软件知识库与提取语义

先做：

- `Proteome Discoverer`
- `MaxQuant`
- `Spectronaut`
- `FragPipe`

重点不是“更多识别”，而是：

- 表达量列不要混选
- 默认过滤建议和执行口径一致
- normalized / non-normalized 语义要清楚

### P2：强化预处理决策

重点是：

- 研究设计推断是否合理
- normalization 推荐是否合理
- group-aware filtering 是否真的有重复支持
- targeted 数据是否避免 discovery 风格强过滤

### P3：优化默认输出

重点是：

- 对不同软件做更自然的 user-facing exporter
- 继续压缩用户不需要的技术噪声字段
- 保留 audit 层供追溯

## 禁止事项

以下做法默认禁止，除非明确完成跨层同步：

1. 只改 YAML，不改运行逻辑
2. 只改运行逻辑，不改测试
3. 在 extraction 层静默删除 feature
4. 在 views 层混合多种表达量语义
5. 把 `none` 放进 normalization 方法候选，导致推荐语义混乱
6. 用 `gene_symbol` 去装 description / target label / accession
7. 无 metadata 时假装做 group-aware 或 batch-aware 分析
8. 把 audit 输出重新塞回默认输出

## 开发顺序模板

每次任务都尽量按这个顺序做：

1. 先判断任务属于哪一层
2. 明确单一 source of truth
3. 只改本层 + 紧邻消费层
4. 同步更新测试
5. 必要时更新文档
6. 跑对应回归
7. 再跑一次真实数据验证

## 常见任务对应的正确落点

### “识别错了”

先看：

- `recognition/`
- 软件 signature

不要先改：

- preprocessing
- exporter

### “表达量列选错了”

先看：

- `knowledge/software/*.yaml`
- `extraction/bundle.py`
- `views/matrix.py`

不要先改：

- M01 图
- report 文案

### “默认过滤不合理”

先看：

- `knowledge/software/*.yaml`
- `preprocessing_decision.py`

不要只改其中一个。

### “输出太复杂”

先看：

- `exporters/`
- `core.py`

不要先删内部 canonical / audit 结构。

## 测试要求

修改不同层时，至少补这些回归：

### 改 Recognition

- `tests/test_recognition.py`
- `tests/test_cli.py`

### 改 Knowledge / Extraction / Views

- `tests/test_knowledge.py`
- `tests/test_extraction.py`
- `tests/test_views.py`

### 改 Preprocessing Decision / Preprocessing

- `tests/test_preprocessing_decision.py`
- `tests/test_preprocessing.py`
- `tests/test_api.py`

### 改输出或 CLI/MCP

- `tests/test_api.py`
- `tests/test_cli.py`
- `tests/test_mcp.py`

### 每次较大改动后的最低要求

```bash
PYTHONPATH=src python3 -m unittest -v
```

如果任务涉及真实科研语义，还需要补一轮真实数据测试，优先使用：

- `test_tmp/PDB-2025-0507-KF20251224006-DIANN-software`

## 真实数据验收最少检查项

每次真实数据测试至少确认：

- 软件识别是否正确
- study design 是否合理
- effective steps / skipped steps 是否符合预期
- 默认结果文件是否完整
- stderr 是否为空
- 图是否全部生成

## 任务完成时的汇报模板

建议固定按这 6 点汇报，减少沟通噪音：

1. 改动目标
2. 改了哪些层
3. 改了哪些文件
4. 科研语义上修正了什么
5. 测试跑了什么
6. 是否做了真实数据验证

## 当前最值得继续审查的方向

按优先级：

1. `Proteome Discoverer` profile 细化
2. `MaxQuant` profile 细化
3. `Spectronaut` 宽表 / 长表差异
4. `FragPipe` abundance 语义拆分
5. 不同软件的 user-facing exporter

## 一句话原则

先稳住语义，再扩展覆盖；先做一条深主链，再做多软件横向支持。

# 热更新规则

`proteomics-qc-agent` 仍然支持两层规则：

- 内置规则：`src/proteomics_qc/resources/rules/builtin_output_rules.yaml`
- 用户规则：`data/software/rules/user/*.yaml`

当前推荐用途不是扩展更多软件，而是覆盖本地 DIA-NN 变体，比如：

- 列名被实验平台重命名
- header 不在第一行
- zip 内部成员选择
- 样本列需要显式指定

## 默认搜索路径

- `./data/software/rules`
- `./data/software/rules/user`

也可以显式指定额外路径：

```bash
pqc inspect-input --input ./unknown_export.tsv --rule-dir ./my_rules
```

## 推荐工作流

1. 先尝试自动识别

```bash
pqc inspect-input --input ./your_export.tsv
```

2. 如果未识别，启用交互式规则草稿

```bash
pqc inspect-input --input ./your_export.tsv --interactive
```

3. 将规则保存为本地 DIA-NN 变体

```bash
pqc inspect-input \
  --input ./your_export.tsv \
  --interactive \
  --save-rule ./data/software/rules/user/diann_local.yaml
```

4. 再运行导入或 QC

```bash
pqc run \
  --input ./your_export.tsv \
  --meta ./data/software/meta/sample_info_demo.csv \
  --input-mode diann_local \
  --output ./output/diann_local
```

这一步仍然会走当前新主链：

`识别 -> 知识库 -> raw bundle -> analysis view -> 初步 QC -> 预处理 -> 正式分析`

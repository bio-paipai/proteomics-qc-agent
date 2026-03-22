# 真实案例说明

本目录现在保留仓库公开分发的用户示例，用于：

- 演示 `pqc inspect-input`
- 演示 `recognition -> knowledge -> raw bundle -> analysis view -> preprocessing -> M01`
- 作为公开示例入口，与 `tests/assets/` 的内部测试夹具区分开

## 已收录案例

| 软件 | 本地文件 | 大小 | 类型 | 说明 | 来源 |
| --- | --- | ---: | --- | --- | --- |
| DIA-NN | `DIA-NN/report.pg_matrix_ProtE.tsv` | 64,174 B | 可直接用于 M01 | 真实 protein-group matrix 导出 | [ProtE / report.pg_matrix.tsv](https://raw.githubusercontent.com/theomargel/ProtE/master/inst/extdata/report.pg_matrix.tsv) |

当前真正带完整公开数据文件的示例仍然是 DIA-NN。

配套 metadata 位于 `../meta/sample_info_demo.csv`。

## 使用建议

```bash
pqc run \
  --input data/software/cases/DIA-NN/report.pg_matrix_ProtE.tsv \
  --meta data/software/meta/sample_info_demo.csv \
  --output ./output/diann_demo
```

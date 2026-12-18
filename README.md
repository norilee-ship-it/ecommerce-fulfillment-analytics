# E-commerce Fulfillment Analytics
## 电商订单履约与用户体验分析

[English](#english) · [中文](#中文) · [Reproduce / 复现](#reproduce) · [Data license / 数据许可](#license)

**99,441 orders** · **96,470 measurable deliveries** · **93.23% on time** · **23.10 days P90**

Python / Pandas · DuckDB SQL · Power BI / DAX · SciPy · Excel

![Power BI — volume, on-time performance and fulfillment stages / 订单规模、准时率与阶段耗时](assets/fulfillment.png)

## English

**Which delivery problems should operations investigate first?** Across Olist's historical orders, São Paulo (SP) had the most late deliveries, while Rio de Janeiro (RJ) combined high volume with a much higher late rate. Together they accounted for **3,315 of 6,534 late orders**.

| Customer state | Eligible orders | Late orders | Late rate | P90 delivery time |
|---|---:|---:|---:|---:|
| SP | 40,494 | 1,820 | 4.49% | 15.77 days |
| RJ | 12,350 | 1,495 | 12.11% | 29.09 days |

Start with transit handoffs in RJ and high-volume routes in SP. Across 95,082 orders with complete, ordered timestamps, late orders spent an average of 27.88 days in transit versus 8.00 days for on-time orders. This comparison cannot establish carrier fault.

### Does missing the promised date matter for similar waits?

Among customers waiting more than 7 and up to 14 days, **32.59%** of late reviews were negative (313 ratings), compared with **8.75%** for early deliveries (39,482 ratings). Matching on whole days waited, customer state and purchase month produced a **33.61 percentage point** gap, weighted by late ratings. Only 1,060 of 6,381 late ratings met the overlap rule of at least five ratings per group per cell.

![Power BI — ratings, delivery promise and waiting time / 评分、交付承诺与等待时间](assets/experience.png)

| Review definition / 评价口径 | On time / 按期 | Late / 延期 | Gap / 差距 |
|---|---:|---:|---:|
| Latest rating / 末次评分 | 9.27% | 62.42% | 53.15 pp |
| After receipt only / 仅签收后 | 9.25% | 19.44% | 10.19 pp |

The denominator changes. Only 1,908 late ratings remain after excluding pre-delivery feedback. Test proactive delay notifications with randomized groups and a common follow-up window before claiming an improvement.

## 中文

**优先查哪些订单？** 圣保罗州（SP）延期量最大，里约热内卢州（RJ）同时面临较高的延期率和订单量。两州贡献全平台 **50.73%** 的延期订单。建议优先排查 RJ 的运输交接，再看 SP 的高量线路。阶段齐全的订单中，延期组运输平均多用 19.87 天，备货平均多用 2.92 天。现有数据不足以确定承运商责任。

**等待时间接近时，超过预计日期还与差评有关吗？** 将实际等待整天数、所在州和下单月份同时分层，每组至少 5 条评分，保留 102 个可比单元。以延期评分数加权，两组差评率相差 **33.61 个百分点**。可比单元仅覆盖 1,060 条延期评分，结果不宜外推至全部订单。

**评价时点改变了结论的适用范围。** 4,795 条评价在签收前提交。仅看签收后的反馈时，延期组评分从 6,381 条减少到 1,908 条。建议分别跟踪等待期间与签收后的体验，并通过随机试验评估主动告知物流异常的效果。

### Methods / 指标与方法

- **Grain / 粒度** — Aggregate payments and items separately before joining. 商品和支付先各自按订单汇总，防止金额重复。金额以分计算，已送达商品额不含运费。
- **Eligibility / 分母** — Compare actual and promised calendar dates for valid delivered orders. 提前和当天均算按期。履约耗时按连续天数计算。月度归属按下单月，首尾月份不完整。
- **Ratings / 评价** — Negative = 1–2 stars among rated eligible orders. 同一订单取最后有效评分，同一时点冲突留空。双侧 Mann–Whitney U 检验比较评分分布，p < 0.001，秩二列相关系数 0.638。极小 p 值在 CSV 中可能显示为 0。Observational comparisons do not establish causality.
- **Validation / 核验** — Excel, DuckDB and Power BI agreed for March 2018. 7,211 笔下单，7,003 笔可判定，1,328 笔延期，准时率 81.04%，已送达商品额 953,356.25 BRL。

### Explore / 项目导航

| Area | Files |
|---|---|
| Data quality / 质量与字段 | [Dictionary](docs/Olist_中文数据字典.md) · [Audit](scripts/audit_olist.py) · [HTML report](docs/Olist_数据质量评估报告.html) |
| Analysis / 分析过程 | [Preparation](notebooks/01_clean.ipynb) · [SQL](sql/metrics.sql) · [Statistics](notebooks/02_explore.ipynb) |
| Reporting / 报表 | [DAX](docs/DAX.md) · [Power BI generator](scripts/04_bi.py) · [Excel generator](scripts/06_workbook.py) |
| Evidence / 结果 | [Regional](reports/regions.csv) · [Monthly](reports/monthly.csv) · [Stages](reports/stages.csv) · [Ratings](reports/experience.csv) · [Tests](reports/tests.csv) · [Recommendations](docs/findings.md) |

![Statistical comparisons / 统计对照](reports/insights.png)

## Reproduce

Tested on Windows with Python 3.13 and Power BI Desktop. Download [Olist's original archive](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and extract its nine CSV files directly into `data/raw/`. Run from the repository root in PowerShell. The audit verifies the original hashes.

将原版 9 张 CSV 直接解压到 `data/raw/`，不要用 Excel 重新保存。以下命令会重建分析表和报表，先备份手工修改的派生文件。若系统没有微软雅黑，中文统计图需配置本机可用字体。

```powershell
py -3.13 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements-lock.txt
& $py scripts/audit_olist.py
& $py scripts/01_prepare.py
& $py scripts/02_sql.py
& $py scripts/03_stats.py
& $py scripts/04_bi.py
& $py scripts/05_excel.py
& $py scripts/06_workbook.py
```

Open `reports/BI/Olist.pbip` in Power BI Desktop and select **Refresh**. The generator uses your local CSV path. Excel output is `reports/checks.xlsx`. Raw data, row-level extracts, database and embedded-data binaries stay local.

用 Power BI Desktop 打开生成的 PBIP 并刷新，可另存为 PBIX。迁移目录后重跑第 04 步以更新路径。数据库位于 `data/olist.duckdb`。若使用 DBeaver，重建前先关闭写连接。

## License

Source / 来源：Olist, [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Changes include validation, aggregation, derived measures, statistical comparisons and visualization. Dataset-derived tables, charts and report screenshots are shared under the same license. This independent portfolio project is not endorsed by Olist.

本项目对匿名历史数据进行了核验、聚合、指标计算和可视化。衍生数据表、图表和报表截图沿用原数据的署名、非商业性使用及相同方式共享许可。

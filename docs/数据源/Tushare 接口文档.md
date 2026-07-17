# Tushare 接口文档

> 核对日期：2026-07-17。Tushare 的积分门槛、频率和字段会调整，实际使用前应以对应官方页面为准。

## 1. 接入方式

Tushare Pro 使用 Token 鉴权。Python SDK 的基本初始化方式如下：

```python
import os
import tushare as ts

pro = ts.pro_api(os.environ["TUSHARE_TOKEN"])
```

不要把 Token 写入脚本、Notebook、日志或 Git。项目本地统一使用 `.env` 中的 `TUSHARE_TOKEN`，部署到 GitHub Actions 时使用 Repository Secret。

Pro HTTP 请求的核心结构为 `api_name`、`token`、`params` 和 `fields`。项目的轻量客户端实现见 `data_provider/tushare_fetcher.py` 中的 `_TushareHttpClient`。

## 2. 示例使用的核心接口

| 接口 | 用途 | 常用输入 | 主要输出 | 官方限制摘要 |
| --- | --- | --- | --- | --- |
| `stock_basic` | A 股代码、名称、行业、上市状态 | `ts_code`、`list_status`、`exchange` | `ts_code`、`symbol`、`name`、`industry`、`list_date` | 单次最多约 6000 行；2000 积分起；每分钟 50 次 |
| `trade_cal` | 交易日与前一交易日 | `exchange`、`start_date`、`end_date`、`is_open` | `cal_date`、`is_open`、`pretrade_date` | 2000 积分起 |
| `daily` | A 股未复权日线 | `ts_code`、`trade_date`、`start_date`、`end_date` | OHLC、涨跌、成交量、成交额 | 基础积分可用；单次最多 6000 行；页面标注基础频率每分钟 500 次 |
| `adj_factor` | A 股复权因子 | `ts_code`、日期范围 | `trade_date`、`adj_factor` | 2000 积分起，5000 积分以上可高频调用 |
| `daily_basic` | 换手率、估值、市值等每日指标 | `ts_code` 或 `trade_date`、日期范围 | `turnover_rate`、`pe_ttm`、`pb`、`total_mv` 等 | 2000 积分起；单次最多 6000 行 |

官方页面：

- [股票基础信息 stock_basic](https://tushare.pro/document/2?doc_id=25)
- [交易日历 trade_cal](https://tushare.pro/document/2?doc_id=26)
- [A 股日线 daily](https://tushare.pro/document/2?doc_id=27)
- [复权因子 adj_factor](https://tushare.pro/document/2?doc_id=28)
- [每日指标 daily_basic](https://tushare.pro/document/2?doc_id=32)
- [接口权限说明](https://tushare.pro/document/1?doc_id=108)

## 3. 与本项目相关的扩展接口

| 类别 | 接口 | 本项目用途或边界 |
| --- | --- | --- |
| A 股行情 | `daily` | 普通股票历史日线；TushareFetcher 的主要确定性数据入口 |
| 基金行情 | `fund_daily` | ETF 历史日线；由代码前缀识别后切换 |
| 港股行情 | `hk_daily` | 港股历史日线；单次最多 5000 行，需要单独权限 |
| 股票列表 | `stock_basic`、`hk_basic`、`us_basic` | A/H/美股代码表工具；核心 fetcher 的日线能力不等于全部市场都支持 |
| 筹码分布 | `cyq_chips` | A 股每日价位占比；5000 积分起，适合作为分析增强项 |
| 行业资金流 | `moneyflow_ind_ths` | 同花顺行业资金流；6000 积分起 |
| 板块资金流 | `moneyflow_ind_dc` | 东财行业/概念/地域资金流；6000 积分起 |
| 实时数据 | `rt_k`、`rt_sw_k` 等 | 权限和频率要求更高；`rt_sw_k` 需要单独申请权限 |

扩展接口官方页面：

- [港股基础信息](https://tushare.pro/document/2?doc_id=191)
- [港股日线 hk_daily](https://tushare.pro/document/2?doc_id=192)
- [美股基础信息](https://tushare.pro/document/2?doc_id=252)
- [美股日线](https://tushare.pro/document/2?doc_id=254)
- [每日筹码分布 cyq_chips](https://tushare.pro/document/2?doc_id=294)
- [行业资金流 moneyflow_ind_ths](https://tushare.pro/document/2?doc_id=343)
- [板块资金流 moneyflow_ind_dc](https://tushare.pro/document/2?doc_id=344)
- [申万实时行情 rt_sw_k](https://tushare.pro/document/2?doc_id=417)

## 4. 数据组合示例

`daily`、`adj_factor` 和 `daily_basic` 都可以按 `ts_code + trade_date` 合并：

```python
merged = daily.merge(adj_factor, on=["ts_code", "trade_date"], how="left")
merged = merged.merge(daily_basic, on=["ts_code", "trade_date"], how="left")
latest_factor = merged["adj_factor"].dropna().iloc[-1]
merged["qfq_close"] = merged["close"] * merged["adj_factor"] / latest_factor
```

`daily` 返回未复权行情，不能直接把历史收盘价当作连续可比价格。计算收益率或均线时，应明确采用不复权、前复权还是后复权口径。

## 5. 权限、频率与错误处理

- 2026-07-17 实测：用户确认账号为 120 积分后，`daily`、`stock_basic`、`trade_cal`、`adj_factor`、`daily_basic` 均成功返回数据。该结果与部分官方页面展示的基础积分门槛不同，可能与新用户权益、活动权限或账号单独授权有关；程序应以真实 API 响应为准，不能只根据可见积分推断权限。
- 积分通常是接口准入门槛，不是每次调用扣减的余额。
- 不同接口的最低积分不同。`daily` 成功而 `stock_basic` 或 `daily_basic` 失败，通常表示权限差异，不代表 Token 无效。
- 限制日期范围和返回字段，避免按全市场、全历史重复拉取。
- 对基础信息、交易日历等低频变化数据做本地缓存。
- 遇到权限不足、限流、网络超时和空数据时分别处理，不要统一吞掉异常。
- 生产链路应保留 AkShare、Efinance、Tencent、Baostock、YFinance 等 fallback，不能让单个商业源失败拖垮分析任务。

## 6. 本仓库示例

综合示例位于：

```text
examples/北科大2026/06_tushare的综合应用.py
```

脚本从环境变量读取 Token，先获取单只 A 股日线，再按账号权限补充股票基础信息、交易日历、复权因子和每日指标。Tushare 基础日线不可用时，脚本复用项目 `DataFetcherManager` 继续现有 fallback，并明确打印最终日线来源；不会把其他来源的数据标记成 Tushare 成功。

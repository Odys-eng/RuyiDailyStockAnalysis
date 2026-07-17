# Tushare 在本项目的应用

## 1. 定位

Tushare 是项目中的可选 Token 型数据源，主要增强 A 股日线、实时行情、股票名称、市场统计、行业资金流、筹码分布和 AlphaSift 全市场快照。它不是唯一数据源；项目通过多数据源路由、熔断和 fallback 保证单源失败时继续运行。

## 2. 配置入口

本地 `.env`：

```env
TUSHARE_TOKEN=从安全位置填写
```

运行时由 `src/config.py:1623` 读取。GitHub Actions 的 `.github/workflows/00-daily-analysis.yml` 已映射同名 Secret。不要把 Token 写入 `.env.example`、代码或文档。

可选优先级配置：

```env
# Fetcher 默认优先级；Token 可用时当前实现会动态提升
TUSHARE_PRIORITY=2

# 显式指定实时源时，以这里的顺序为准
REALTIME_SOURCE_PRIORITY=tushare,tencent,akshare_sina,efinance,akshare_em
```

如果没有显式设置 `REALTIME_SOURCE_PRIORITY`，`src/config.py:2645` 会在检测到 Token 后自动把 `tushare` 加到默认实时源最前面。

## 3. 客户端与鉴权

核心实现是 `data_provider/tushare_fetcher.py:75` 的 `_TushareHttpClient`。它直接向 Tushare Pro API POST：

```text
api_name + token + params + fields
```

这条核心链路不依赖官方 SDK 对象，目的是降低 Docker、PyInstaller 和多虚拟环境中的缺包风险。`requirements.txt` 仍安装官方 SDK，部分旧实时能力和课程示例会使用它。

`TushareFetcher._init_api()` 在 Token 存在时创建客户端；没有 Token 时 provider 不可用。`DataFetcherManager._init_default_fetchers()` 只有检测到 Token 才实例化该 fetcher，避免批量任务反复探测一个必然失败的来源。

## 4. 日线与市场路由

### 历史日线

`data_provider/tushare_fetcher.py:439` 根据代码类型选择接口：

- 普通 A 股：`daily`
- ETF：`fund_daily`
- 港股：`hk_daily`
- 美股：当前 `TushareFetcher` 日线路径明确拒绝，交给 YFinance、Longbridge 或其他支持源

接口结果会转换为项目统一 OHLCV 字段，再由 `DataFetcherManager.get_daily_data()` 参与多源 fallback。

### 实时行情

`data_provider/tushare_fetcher.py:670` 生成 `UnifiedRealtimeQuote`。统一管理器入口是 `data_provider/base.py:1721`，按 `REALTIME_SOURCE_PRIORITY` 选择来源，并记录 fallback 与诊断元数据。

Tushare 实时接口的积分和权限通常高于基础日线。真实行情失败不能简单解释为 Token 无效，应该继续尝试 Tencent、AkShare Sina、Efinance 和 AkShare EM。

## 5. 分析增强能力

| 能力 | 源码入口 | Tushare 接口 | 下游用途 |
| --- | --- | --- | --- |
| 股票名称/列表 | `get_stock_name()`、`get_stock_list()` | `stock_basic`、`hk_basic` | 股票索引、名称展示、代码解析 |
| 主要指数 | `get_main_indices()` | 指数/实时接口 | 大盘上下文和复盘 |
| 市场涨跌统计 | `get_market_stats()` | `rt_k` 等 | 市场宽度和大盘复盘 |
| 行业板块排行 | `get_sector_rankings()` | `moneyflow_ind_ths`、`moneyflow_ind_dc` | 行业强弱、市场结构上下文 |
| 筹码分布 | `get_chip_distribution()` | `cyq_chips` | 成本区间、获利盘与风险判断 |
| 交易日历 | `_get_trade_dates()` | `trade_cal` | 盘中/盘后取数日期选择 |

行业排行由统一管理器继续执行 AkShare、Tushare、Efinance 等 fallback；筹码接口也接入熔断器，单次失败不会直接终止整条分析流程。

## 6. AlphaSift 选股

`src/services/alphasift_service.py:1887` 根据 Token 动态决定全市场快照源：

```text
有 Token：tushare -> sina -> efinance -> akshare_em -> em_datacenter
无 Token：sina -> efinance -> akshare_em -> em_datacenter
```

这只改变运行期默认值，不会重写用户 `.env`。用户显式配置的 `SNAPSHOT_SOURCE_PRIORITY` 仍应优先尊重。

## 7. 数据流与边界

```text
.env / Secret
  -> Config.tushare_token
  -> DataFetcherManager 按需实例化 TushareFetcher
  -> 轻量 HTTP Client 调用 Pro API
  -> 标准化日线 / UnifiedRealtimeQuote / ChipDistribution
  -> 缓存、熔断、fallback 与运行诊断
  -> 技术分析、市场复盘、Agent 工具、报告上下文
```

边界说明：

- Token 可用不代表所有接口都有权限。
- 港股、实时行情、筹码和行业资金流常需要更高积分或单独权限。
- 当前核心 fetcher 不承担美股日线，不能因为 Tushare 官方有美股接口就宣称项目已走该路径。
- `TUSHARE_TOKEN` 会提高来源优先级，但免费来源仍是必要 fallback。
- 接口字段和频率以官方实时文档为准，源码注释中的历史配额数字可能漂移。

## 8. 验证建议

2026-07-17 复测中，用户确认账号达到 120 积分后，综合示例的五个 Tushare 接口全部成功，日线来源明确为 `Tushare Pro`，未触发项目 fallback。账号权限可能高于公开积分页面的通用门槛，仍应逐接口验证。

1. 先确认 `Config.tushare_token` 为非空，但不要打印值。
2. 用单只股票、短日期范围调用 `daily` 验证认证和基础权限。
3. 再分别验证 `stock_basic`、`trade_cal`、`daily_basic` 等高积分接口。
4. 通过 `DataFetcherManager` 验证标准化结果与 fallback，而不是只验证 SDK DataFrame。
5. 检查日志和诊断中没有 Token，且错误明确区分权限、限流、网络和空数据。

课程综合示例还会在 Tushare 日线因权限不可用时复用 `DataFetcherManager`，用于验证项目真实 fallback。验收时必须同时查看每个 Tushare 接口状态和最终日线来源，不能只看脚本退出码。

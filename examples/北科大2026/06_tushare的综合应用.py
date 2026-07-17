from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

import pandas as pd
import tushare as ts
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_TS_CODE = "000001.SZ"
DEFAULT_DAYS = 30


@dataclass
class ApiResult:
    name: str
    data: pd.DataFrame | None = None
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.data is not None and not self.data.empty


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="组合 Tushare 日线、复权和每日指标")
    parser.add_argument("--ts-code", default=DEFAULT_TS_CODE, help="Tushare 股票代码")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS, help="查询最近自然日天数")
    return parser


def load_token() -> str:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    token = (os.getenv("TUSHARE_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("未配置 TUSHARE_TOKEN，请先在项目 .env 中安全配置")
    return token


def sanitize_error(exc: Exception, token: str) -> str:
    message = str(exc).replace(token, "***")
    message = re.sub(r"(?i)(token\s*[=:：]?\s*)[^\s,;]+", r"\1***", message)
    message = re.sub(r"\b[a-fA-F0-9]{32,}\b", "***", message)
    if any(word in message.lower() for word in ("token不对", "invalid token", "认证失败")):
        return "认证失败：Token 无效或未生效"
    if any(word in message for word in ("权限", "积分", "没有访问该接口")):
        return "当前账号权限或积分不足"
    if any(word in message.lower() for word in ("频率", "每分钟", "rate limit", "too many")):
        return "接口调用频率受限"
    return message[:240] or type(exc).__name__


def call_api(name: str, token: str, function: Callable[[], pd.DataFrame]) -> ApiResult:
    try:
        data = function()
    except Exception as exc:
        return ApiResult(name=name, error=sanitize_error(exc, token))
    if data is None or data.empty:
        return ApiResult(name=name, data=pd.DataFrame(), error="接口返回空数据")
    return ApiResult(name=name, data=data)


def merge_optional(base: pd.DataFrame, result: ApiResult, columns: list[str]) -> pd.DataFrame:
    if not result.ok or result.data is None:
        return base
    available = [column for column in columns if column in result.data.columns]
    keys = [column for column in ("ts_code", "trade_date") if column in result.data.columns]
    if len(keys) != 2:
        return base
    return base.merge(result.data[keys + available], on=keys, how="left")


def print_status(result: ApiResult) -> None:
    if result.ok and result.data is not None:
        print(f"[成功] {result.name}: {len(result.data)} 行")
    else:
        print(f"[降级] {result.name}: {result.error}")


def fetch_project_daily_fallback(
    ts_code: str,
    start_date: date,
    end_date: date,
    days: int,
) -> tuple[pd.DataFrame, str]:
    """复用项目统一数据源管理器，不在课程示例中另造抓取链路。"""
    from data_provider.base import DataFetcherManager

    manager = DataFetcherManager()
    frame, source = manager.get_daily_data(
        ts_code.split(".", 1)[0],
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        days=days,
    )
    normalized = frame.copy()
    normalized["ts_code"] = ts_code
    normalized["trade_date"] = pd.to_datetime(normalized["date"]).dt.strftime("%Y%m%d")
    normalized["vol"] = normalized["volume"]
    required = ["ts_code", "trade_date", "open", "high", "low", "close", "vol", "amount", "pct_chg"]
    missing = [column for column in required if column not in normalized.columns]
    if missing:
        raise RuntimeError(f"项目 fallback 结果缺少字段：{', '.join(missing)}")
    return normalized[required], source


def main() -> int:
    args = build_parser().parse_args()
    if args.days < 5 or args.days > 365:
        print("--days 必须在 5 到 365 之间")
        return 2

    ts_code = args.ts_code.strip().upper()
    if re.fullmatch(r"\d{6}\.(SH|SZ|BJ)", ts_code) is None:
        print("--ts-code 必须是 Tushare A 股格式，例如 000001.SZ")
        return 2

    try:
        token = load_token()
    except RuntimeError as exc:
        print(exc)
        return 3

    end_date = date.today()
    start_date = end_date - timedelta(days=args.days)
    start_text = start_date.strftime("%Y%m%d")
    end_text = end_date.strftime("%Y%m%d")
    pro = ts.pro_api(token)

    daily = call_api(
        "daily",
        token,
        lambda: pro.daily(
            ts_code=ts_code,
            start_date=start_text,
            end_date=end_text,
            fields="ts_code,trade_date,open,high,low,close,pct_chg,vol,amount",
        ),
    )
    stock_basic = call_api(
        "stock_basic",
        token,
        lambda: pro.stock_basic(
            ts_code=ts_code,
            fields="ts_code,symbol,name,industry,market,list_date",
        ),
    )
    trade_cal = call_api(
        "trade_cal",
        token,
        lambda: pro.trade_cal(
            exchange="SSE",
            start_date=start_text,
            end_date=end_text,
            fields="exchange,cal_date,is_open,pretrade_date",
        ),
    )
    adj_factor = call_api(
        "adj_factor",
        token,
        lambda: pro.adj_factor(ts_code=ts_code, start_date=start_text, end_date=end_text),
    )
    daily_basic = call_api(
        "daily_basic",
        token,
        lambda: pro.daily_basic(
            ts_code=ts_code,
            start_date=start_text,
            end_date=end_text,
            fields="ts_code,trade_date,turnover_rate,pe_ttm,pb,total_mv",
        ),
    )

    results = [daily, stock_basic, trade_cal, adj_factor, daily_basic]
    for result in results:
        print_status(result)

    daily_source = "Tushare Pro"
    if daily.ok and daily.data is not None:
        combined = daily.data.copy()
    else:
        try:
            combined, daily_source = fetch_project_daily_fallback(
                ts_code,
                start_date,
                end_date,
                args.days,
            )
        except Exception as exc:
            print(f"[失败] 项目日线 fallback: {sanitize_error(exc, token)}")
            print("Tushare 与项目其他数据源均未提供可用日线，无法继续综合分析")
            return 1
        print(f"[回退成功] 项目日线来源: {daily_source}, {len(combined)} 行")

    combined = merge_optional(combined, adj_factor, ["adj_factor"])
    combined = merge_optional(
        combined,
        daily_basic,
        ["turnover_rate", "pe_ttm", "pb", "total_mv"],
    )
    combined = combined.sort_values("trade_date").reset_index(drop=True)

    if "adj_factor" in combined.columns and combined["adj_factor"].notna().any():
        latest_factor = float(combined["adj_factor"].dropna().iloc[-1])
        combined["qfq_close"] = combined["close"] * combined["adj_factor"] / latest_factor
        return_column = "qfq_close"
    else:
        return_column = "close"

    latest = combined.iloc[-1]
    first = combined.iloc[max(0, len(combined) - 6)]
    period_return = (float(latest[return_column]) / float(first[return_column]) - 1) * 100
    name = ts_code
    if stock_basic.ok and stock_basic.data is not None and "name" in stock_basic.data.columns:
        name = str(stock_basic.data.iloc[0]["name"])

    print("\n综合结果")
    print(f"股票: {name} ({ts_code})")
    print(f"日线来源: {daily_source}")
    print(f"有效交易日: {len(combined)}")
    print(f"日期范围: {combined.iloc[0]['trade_date']} - {latest['trade_date']}")
    print(f"最新收盘价: {float(latest['close']):.2f}")
    print(f"近 5 个交易日收益率: {period_return:.2f}%")
    print(f"区间平均成交量（项目标准口径）: {combined['vol'].mean():.2f}")
    if "turnover_rate" in combined.columns and pd.notna(latest.get("turnover_rate")):
        print(f"最新换手率: {float(latest['turnover_rate']):.2f}%")
    if "pe_ttm" in combined.columns and pd.notna(latest.get("pe_ttm")):
        print(f"最新 PE(TTM): {float(latest['pe_ttm']):.2f}")
    if trade_cal.ok and trade_cal.data is not None and "is_open" in trade_cal.data.columns:
        open_days = int(pd.to_numeric(trade_cal.data["is_open"], errors="coerce").fillna(0).sum())
        print(f"交易日历开市日: {open_days}")

    print("完成：Tushare 权限结果已记录，综合统计使用上方明确标注的日线来源")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

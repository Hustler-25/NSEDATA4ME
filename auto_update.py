"""Unattended daily update: sync NSE data, push changes to AmiBroker, audit them.

Save inside the NSEDATA4ME folder (Windows, pip install pywin32):
    python auto_update.py "D:\\AmiData\\NSE"

First copy amibroker\\nse_eod.format (made by nse_to_amibroker.py) into AmiBroker's
Formats folder. Optional AI review: set the ANTHROPIC_API_KEY environment variable.
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from loader import load_actions, load_data

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "amibroker"
STATE = OUT / "state.json"
REPORTS = OUT / "reports"
COLS = ["symbol", "date", "open", "high", "low", "close", "volume"]


def fingerprints(df):
    """Per symbol: where each adjustment factor starts. Changes on any new action."""
    f = df["adj_factor"].round(6)
    starts = df[(df["symbol"] != df["symbol"].shift()) | (f != f.shift())]
    result = {}
    for s, d, x in zip(starts["symbol"], starts["date"], starts["adj_factor"]):
        result.setdefault(s, []).append([f"{d:%Y%m%d}", round(float(x), 6)])
    return result


def audit(ab, df, symbols):
    """Read quotes back from AmiBroker and compare them with the database."""
    problems = []
    for symbol in symbols:
        want = df[df["symbol"] == symbol]
        want = dict(zip(want["date"].dt.strftime("%Y%m%d"), want["close"]))
        quotes = ab.Stocks(symbol).Quotations
        have = {}
        for i in range(quotes.Count):
            q = quotes(i)
            have[q.Date.strftime("%Y%m%d")] = q.Close
        bad = [d for d, c in want.items()
               if d not in have or abs(have[d] - c) > max(0.02, c * 0.0001)]
        extra = set(have) - set(want)
        if bad or extra:
            problems.append(f"{symbol}: {len(bad)} wrong/missing, {len(extra)} extra dates")
    return problems


def ai_review(df, symbols):
    """Second opinion on changed stocks. It only comments; it never edits data."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or not symbols:
        return "AI review not run."
    actions = load_actions(adjusting_only=True)
    evidence = []
    for s in symbols[:20]:
        acts = actions[actions["symbol"] == s].tail(3)
        prices = df[df["symbol"] == s]
        windows = []
        for ex in pd.to_datetime(acts["ex_date"]):
            i = prices["date"].searchsorted(ex)
            windows.append(prices.iloc[max(i - 3, 0):i + 3][
                ["date", "close", "adj_factor"]].to_csv(index=False))
        evidence.append(f"## {s}\n{acts.to_csv(index=False)}\n" + "\n".join(windows))
    prompt = ("Check these NSE split/bonus/demerger adjustments. Closes are already "
              "adjusted. For each symbol say OK or REVIEW with a one-line reason, "
              "using only this data.\n\n" + "\n".join(evidence))
    try:
        r = requests.post(
            "https://api.anthropic.com/v1/messages", timeout=120,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json={"model": "claude-sonnet-5-6", "max_tokens": 4000,
                  "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json()["content"])
    except requests.RequestException as e:
        return f"AI review failed: {e}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("database", type=Path, help="existing AmiBroker database folder")
    p.add_argument("--no-sync", action="store_true")
    a = p.parse_args()

    if not a.no_sync:
        subprocess.run([sys.executable, str(ROOT / "sync.py")], cwd=ROOT, check=True)

    df = load_data(include_sme=False).sort_values(["symbol", "date"])
    df = df[COLS + ["adj_factor"]].reset_index(drop=True)
    now = fingerprints(df)
    old = json.loads(STATE.read_text()) if STATE.exists() else None
    first = old is None

    if first:
        changed, removed, rows = sorted(now), [], df
    else:
        changed = sorted(s for s in now if old["symbols"].get(s) != now[s])
        removed = sorted(set(old["symbols"]) - set(now))  # renamed symbols
        new_days = df["date"] > pd.Timestamp(old["last_date"])
        rows = df[df["symbol"].isin(changed) | new_days]

    if rows.empty and not removed:
        print("Nothing new.")
        return 0

    import win32com.client
    ab = win32com.client.Dispatch("Broker.Application")
    if not ab.LoadDatabase(str(a.database)):
        raise SystemExit(f"Could not open AmiBroker database: {a.database}")

    OUT.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    csv = OUT / "update.csv"
    rows[COLS].to_csv(csv, index=False, date_format="%Y%m%d", float_format="%.2f")
    for symbol in removed:
        ab.Stocks.Remove(symbol)
    if not rows.empty and ab.Import(0, str(csv), r"Formats\nse_eod.format") != 0:
        raise SystemExit("AmiBroker import failed. Check its import log.")
    ab.RefreshAll()
    ab.SaveDatabase()

    # Audit every changed stock; on the first load a sample of 50 is enough
    checked = changed[::max(len(changed) // 50, 1)] if first else changed
    problems = audit(ab, df, checked)

    warnings = ROOT / "data" / "logs" / "adjustment_warnings.csv"
    lines = [
        f"Run: {datetime.now():%Y-%m-%d %H:%M}",
        f"Data up to: {df['date'].max():%Y-%m-%d}",
        f"Rows imported: {len(rows):,}",
        f"Stocks rewritten: {len(changed)} {'(first load)' if first else changed}",
        f"Old symbols removed: {removed}",
        f"Audit: {len(checked)} checked, {len(problems)} failed", *problems,
        "", "Adjustment warnings from NSEDATA4ME:",
        warnings.read_text() if warnings.exists() else "none",
        "", ai_review(df, [] if first else changed),
    ]
    report = REPORTS / f"audit_{datetime.now():%Y%m%d_%H%M}.txt"
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report: {report}")

    if problems:
        return 1  # state not saved, so the next run repeats the import
    STATE.write_text(json.dumps(
        {"last_date": f"{df['date'].max():%Y-%m-%d}", "symbols": now}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

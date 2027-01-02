# NSE database roadmap

Status as of 2 Jan 2027. Finish one milestone before starting the next.

**Goal:** a clean, adjusted NSE daily database from 2005, then automatic updates.

| # | Milestone | Status |
|---|---|---|
| 0 | Foundation | Done |
| 1 | Recovery | Done |
| 2 | Safety copy | **Partly done** |
| 3 | Clean data | To do |
| 4 | Full adjustment | To do |
| 5 | Verify and use | To do |
| 6 | Automate | To do |

## 0. Foundation (done)
- [x] Audit of NSE corporate actions, 2005 onwards
- [x] 36 split and bonus corrections
- [x] SBC and UNIWESTBNK bonuses added

## 1. Recovery (done)
- [x] Copy in the corrected `adjuster.py` and `test_adjuster.py`; tests pass
- [x] Restore the actions table and rebuild
- [x] Compare factors with the backup
- [x] Commit and push

**Done when:** 3 warnings (KMSUGAR, MELSTAR, TANFACIND) and only SBC changed (1.25 to 1.5).

**Result:** 165 tests passed. SUNTV's stored prices were still 8x, so adjustments were recalculated for all stocks (now 4x). Pushed as `b9712fd`.

## 2. Safety copy
- [x] Local backup made
- [ ] Copy data and backups to another disk or cloud

**Done when:** one file from the copy opens correctly.

## 3. Clean data
- [ ] Rebuild should recalculate stored prices after the actions table is restored
- [ ] Remove old warnings once the problem is gone
- [ ] Settle the open cases (AHLEAST stays at 2.0; LAKSHVILAS waits for rights)
- [ ] Classifier reads `Rht` and `Capital Reduction`
- [ ] Check 17 schemes, 29 rights and 407 records NSE did not return
- [ ] Check missing trading days, including weekends, and unexplained price jumps

**Done when:** every item is fixed or listed as doubtful with a reason.

## 4. Full adjustment
- [ ] Work out past face values
- [ ] Build rights adjustment, then settle LAKSHVILAS and UNIWESTBNK
- [ ] Fill missing and unreadable dividends where possible
- [ ] Build dividend adjustment

**Done when:** tests pass and sample stocks match hand calculations.

## 5. Verify and use
- [ ] Compare samples with TradingView
- [ ] Set up AmiBroker with adjusted prices, including SME
- [ ] Load the data in Python

**Done when:** one backtest runs and differences from TradingView are explained.

## 6. Automate
- [ ] Daily download and checks
- [ ] Weekly action re-check (last 90 days and upcoming)
- [ ] Yearly full audit

**Done when:** a week of updates runs without manual work and failures are reported.

## Rules
- Agree the plan before writing new code.
- NSE is the reference; TradingView is a second opinion.
- Doubtful actions stay unadjusted and appear in the warning report.
- After each milestone, update this file and the status diagram.

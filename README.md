# US Market Shock Monitor — v2 (test bed)

Live: https://moopheus1.github.io/US-Market-Shock-Monitor-2/

Experimental copy of [v1](https://github.com/moopheus1/US-Market-Shock-Monitor). v1 stays unchanged; changes are tried here first.

**Data:** Parts I/II and the reference panels read v1's published data files (`DATA_BASE` in `index.html`), so v1 and v2 see identical inputs. The only data v2 produces itself is the Edge Tracker (`data/edge_*.json`), which needs no API keys.

## The question v2 answers
Does the Part II pre-market bias score, as read at 8pm SGT, predict anything?

`scripts/edge_tracker.py` rebuilds the score for every trading day since May 2024 from hourly bars that had **already closed** at 8pm SGT (and at 9am ET), using the live formula and weights, then grades it against SPY. `edge-tracker.yml` reruns it after every US close (22:10 UTC Mon–Fri). Past rows are frozen, and rows from **2026-09-30** onward are a live out-of-sample test: the method was fixed before those days happened.

### Backtest result (597 sessions, 2024-05-08 → 2026-09-28, 8pm SGT snapshot)
| Question | Bullish calls right | Bearish calls right | Coin-flip rate |
|---|---|---|---|
| Red or green close (SPY close vs prior close) | 76% | 67% | 56% up / 44% down |
| Gap at the open | 96% | 91% | 59% / 41% |
| **8pm SGT → close (tradeable)** | **51%** | **49%** | 51% / 49% |
| Open → close | 48% | 47% | 52% / 48% |

Read: the score is a good summary of the overnight move, so it labels red/green days well, but all of that is already in the price at 8pm SGT. From 8pm SGT onward it has no edge. ES futures alone track the gap better than the 8-input score (rank correlation 0.87 vs 0.81).

The older v1 claim (0.555 correlation, 78–96% hit rates) compared the score with the gap it was partly built from, using daily bars; it is withdrawn here.

## Size of today (GEX)
`scripts/gex_size.py` (hourly via `fetch-gex.yml`) ranks the latest free SqueezeMetrics GEX against its past year and turns it into an expected move size for the next session. 15-year test, no look-ahead: lowest-GEX band averaged 1.35× a normal day, highest 0.84×, and the pattern held in 2012–19, 2020–24 and 2025–now. It predicts **size, not direction** (next-day green rate is ~54% in every band).

## Risk light (normal size / cut size / stay out)
`scripts/risk_light.py` (hourly, same job as the GEX size) answers one question for the next session: is a 2%+ swing likely? Three stress flags, all known the evening before: VIX closed at 25+, VIX closed above 3-month VIX, GEX negative. **Red** = two or three flags. **Amber** = one flag, or VIX 20+, or GEX in the lowest 20% of its past year. **Green** = none.

Test: 3,625 sessions, May 2012 → Oct 2026, no look-ahead. Thresholds are round numbers picked before testing, not tuned.

| Light | Share of days | Typical move | 1%+ move | 2%+ move | 3%+ move | Closed green |
|---|---|---|---|---|---|---|
| Green | 67% | ±0.50% | 13% | 1.2% | 0.1% | 53% |
| Amber | 25% | ±0.89% | 37% | 7.5% | 1.5% | 57% |
| Red | 8% | ±1.73% | 62% | 31% | 14% | 53% |

Red days had a 2%+ move 23% / 36% / 32% of the time in 2012–19 / 2020–24 / 2025–now.

What it does not do:
- **No direction.** Red days closed green 53% of the time and averaged a small gain. It measures size only.
- **No early warning.** Of the 35 days the S&P fell 3%+, 22 were red the evening before, 10 amber, 3 green. The first hit of a shock (24 Feb 2020, 3 Apr 2025, Brexit) is usually not red. It says a storm is here, not that one is coming.
- **No extra profit.** S&P held every day: 12.6% a year, worst fall 34%. Sitting out red days: 10.2% a year, worst fall 24%. Staying out buys a smoother ride at the cost of return (index only, no costs).

The **overnight alarm** is a live overlay: if S&P futures are already ±1% from the last close, green is lifted to amber. On the 40 such days since May 2024 the rest of the day moved another 1%+ on 38% of them (any day: 14%). Small sample; a caution flag only.

Sessions from **2026-10-06** onward are the live out-of-sample test.

## Correction watch (Part I companion, added 24 Nov 2026)
Part I's signposts are mostly monthly macro data; in the 6 Oct-20 Nov 2026 slide (S&P $7,819 -> $6,910) the count never passed 5/14. `scripts/correction_watch.py` (run hourly inside the pulse loop, written to the `pulse-data` branch) adds a fast light from five daily flags, round thresholds fixed before testing: VIX 25+, VIX above VIX3M, S&P below its 50-day and 200-day averages, HYG/IEF down 2%+ over 20 sessions. Green 0-1, amber 2, red 3+.

Test 2012-2026 (3,744 sessions): red early enough to matter in 7 of 10 S&P falls of 8%+ (late in Feb 2018 and Aug 2024, never in Sep 2020). This autumn: amber from the 22 Oct close ($7,663), red from the 5 Nov close ($7,354). Not a sell signal: after red days the next 20 sessions averaged +2.6% vs +0.7% after green; 37 of 79 red spells saw no further 3% drop. Sitting out red: 9.3%/yr, worst fall 27%, vs holding 12.1%/yr, worst fall 34%. Live test from 2026-11-24.

Part I changes the same day: VIX scored from the same-day Yahoo close (FRED's copy lagged 1-2 days). Making chronic inputs (consumer, CPI, oil) trend-only was tested and rejected: it halved the calm-day reading but removed the model's only early 40%+ call (2022). Inputs stuck on for 3+ months are labelled instead.

## Options-flow forward test
A scheduled task logs big ($100k+) SPY/QQQ options flow from the Rallies connector into `data/flow_log.json` twice each weekday (6:05am ET pre-open, 10:35am ET after the first hour). `edge_tracker.py` grades it after the close.

24 Nov 2026: logging had silently stopped after 23 Oct. Both logger tasks were tied to the home PC, so runs ended in ~3 seconds without logging whenever it was not available; they were replaced by cloud-only tasks. The pre-open run moved from ~8:40am to 6:05am ET because Rallies now switches to the new day at the first extended-hours print (~7:30am ET); pre-open rows holding same-day data are skipped by the grader. No flow history is available for free, so this can only be tested going forward; treat results as noise until ~50 graded days.

## Changes vs v1
1. **Score = futures, VIX, yield, dollar, crude only.** The MOO imbalance entry box is removed entirely; the buy/sell volume proxy is shown as context, not scored. Neither exists at the 8pm SGT read, neither was tested, and including them made the score mean different things at different times of day.
2. **Stale 10Y yield fixed.** ^TNX has no data before 08:20 ET; v1 then scored *yesterday's* yield move as overnight news. v2 skips TNX until it trades.
3. **Stale buy/sell volume flagged.** Before the open, the volume file holds the previous session's bars under a fresh timestamp; v2 labels it as such.
4. **Edge Tracker panel** with the backtest, live forward test and last 10 sessions.
5. **Bias text rewritten** to say what the score measures (overnight move, likely close colour) instead of trading instructions the backtest doesn't support.
6. **NAAIM removed.** Free NAAIM data has been delayed 3 months since 1 Aug 2026.
7. **Volume-proxy colours:** 40–60% up-volume shown neutral (noise band), not red/green.
8. **Fake Yahoo volume repaired (17 Dec 2026).** Yahoo sometimes adds the whole day's earlier volume onto a single 1-min bar, so v1 showed 0.51 for 16 Dec when the real first-4-hours figure was about 0.95. `scripts/breadth.py` subtracts it back out, then checks each ticker against its real day volume (65–110%). A ticker that fails shows "--"; the headline shows "--" unless SPY and QQQ both pass. v1's file is no longer used as a fallback. v1 itself is unchanged.

Not changed on purpose: the score formula and weights. Inputs are raw % changes (not individually scaled as v1's text claimed), so VIX carries more weight than its nominal 15. Changing that would change the score being tested.

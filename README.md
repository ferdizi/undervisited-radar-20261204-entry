# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ferdizi/undervisited-radar-20261204-entry/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ferdizi/undervisited-radar-20261204-entry/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for the [Undervisited Radar](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) bounty on [make.fun](https://make.fun): given a snapshot of Roblox games, rank the undervisited ones (under 25,000 visits) most likely to pass 100,000 visits within the next 30 days.

## How it works

`main.py` (Python 3.13, standard library only) reads one snapshot from
`$MAKEFUN_INPUT_DIR/<id>.in` and writes `{"ranked": [...]}` to
`$MAKEFUN_OUTPUT_DIR/<id>.out`.

- **Despike, iterative (2 passes), medians over post-release days only.**
  A day over 8x the raw median is replaced, as is a day over 3x the
  median whose next day falls more than 15%. Replacements use the clean
  median (median of the days at or below 3x the raw median). A rising
  run is never touched by the 3x rule.
- **Growers (age > 5 days)** are scored on despiked momentum:
  `log1p(linear slope) + log(level vs snapshot median) +
  log(favorites share vs median) + 10 * (recent 7-day log-slope)`,
  with the level term on the last-7-day mean and all slopes over
  post-release days only, so a launch's 0-to-first-day jump cannot pose
  as growth. A stopped-growth veto (-3) and a post-peak retention
  penalty (-6 * max(0, 0.5 - retention), retention on the raw series)
  demote fading spike tails.
- **Young launches (age <= 5)** are scored in their own pool, one slot
  per age band (age <= 2 by a log-product of last-day level, favorites
  ratio and session ratio with a falling-launch veto; age 3-5 by
  `log(session) + favorites share + log1p(slope)`).
- **Week kind** comes from the platform drift of the big ineligible
  games (median last-7 / first-7): viral (>= 1.15) takes 8 growers +
  2 young, normal (>= 0.985) 6 + 2, quiet 3 + 0, and a dead week
  (drift < 0.89) is answered with an empty list.

## Dev score

`grade-local`: **100/100, 13/13 tests passed** (total 9.553/13 on the
public examples: ex1 1.000, p01 0.469, p02 0.469, p03 0.765, p04 0.441,
p05 0.497, p06 0.442, p07 0.788, p08 0.934, p09 0.748, p10-p12 1.000).

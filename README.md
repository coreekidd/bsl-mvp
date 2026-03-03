# MVP Award Estimator (CSV-based)

This project provides an **MVP estimator MVP** that ingests one or many CSV files and outputs a ranked MVP score for players.

## What this improves vs common online MVP formulas

A lot of public MVP formulas do weighted sums of raw stats (points + rebounds + assists + etc.). That is easy, but biased by scale and era/context.

This estimator improves that by:

1. **Using all available numeric stats** from your CSVs (not only a hardcoded tiny set).
2. **Normalizing each metric with z-scores** so different scales are comparable.
3. **Applying directional weights** (penalize turnovers/loss-related metrics; boost advanced impact metrics like BPM/VORP/WS).
4. **Adding context terms** for team success and games played when those columns exist.
5. **Bounding output to 0-100** with a sigmoid for easier interpretation.

## Input expectations

- You can pass one or many CSV files.
- CSVs are merged on shared identity columns when available: `player`, `season`, `team`.
- If no shared identity keys exist between two files, rows are concatenated.
- Any numeric column can contribute to score.

## Quick start

```bash
python -m mvp_estimator.cli path/to/stats.csv
```

With multiple CSVs:

```bash
python -m mvp_estimator.cli box_stats.csv advanced_stats.csv --top 15
```

JSON output:

```bash
python -m mvp_estimator.cli box_stats.csv advanced_stats.csv --json
```

## Suggested CSV columns (optional but useful)

- Identity: `player`, `season`, `team`
- Box stats: `pts`, `ast`, `trb`, `stl`, `blk`, `tov`
- Team context: `wins`, `losses`
- Availability: `games` (or `gp`/`g`)
- Advanced: `bpm`, `vorp`, `ws`, `ts_pct`, `raptor`, `rpm`

## Next improvements you can add

- Position-aware priors
- Era-adjusted relative baselines
- Playoff leverage component
- Opponent-strength schedule adjustment
- Model fitting weights with historical MVP voting data


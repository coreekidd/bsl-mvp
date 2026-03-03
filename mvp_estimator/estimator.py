from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence


DEFAULT_ID_COLUMNS = ("player", "season", "team")

# Positive-impact metrics commonly found in MVP discussions.
POSITIVE_HINTS = {
    "pts", "ppg", "ast", "apg", "trb", "rpg", "reb", "stl", "spg", "blk", "bpg",
    "ws", "ows", "dws", "bpm", "obpm", "dbpm", "vorp", "pie", "per", "e_pm",
    "off_rtg", "def_rtg_inverse", "plus_minus", "on_off", "ts", "ts_pct", "efg", "efg_pct",
    "usg", "usage", "wins", "win_shares", "net_rtg", "rpm", "raptor",
}

# Negative-impact metrics to penalize.
NEGATIVE_HINTS = {
    "tov", "to", "turnovers", "pf", "fouls", "losses", "def_rtg", "drtg", "opp_pts",
}


@dataclass
class MVPResult:
    player_id: str
    score: float
    breakdown: Dict[str, float]


class MVPEstimator:
    """Estimate MVP likelihood from arbitrary CSV stat feeds.

    Formula (improved from common online MVP formulas):
      1) Load all numeric stats across one or many CSV files.
      2) Z-score normalize each metric to make unlike stats comparable.
      3) Apply directional weighting by inferred impact (+ for positive metrics, - for penalties).
      4) Add context components for team success and availability when provided.
      5) Apply nonlinear scaling with sigmoid to bound score in [0, 100].

    This avoids raw-sum formulas that overvalue high-range counting stats.
    """

    def __init__(self, id_columns: Sequence[str] = DEFAULT_ID_COLUMNS) -> None:
        self.id_columns = tuple(id_columns)

    def estimate_from_csvs(self, csv_paths: Sequence[str | Path], top_n: int = 10) -> List[MVPResult]:
        table = self._load_and_merge(csv_paths)
        if not table:
            return []

        numeric_columns = self._numeric_columns(table)
        if not numeric_columns:
            raise ValueError("No numeric metric columns found in CSV input.")

        stats = self._column_stats(table, numeric_columns)

        scored: List[MVPResult] = []
        for row in table:
            raw_score = 0.0
            breakdown: Dict[str, float] = {}

            for col in numeric_columns:
                mean, std = stats[col]
                if std == 0:
                    continue

                value = float(row.get(col, 0) or 0)
                z = (value - mean) / std
                weight = self._column_weight(col)
                contribution = z * weight
                raw_score += contribution
                breakdown[col] = round(contribution, 4)

            # Team-success context (if present)
            wins = self._first_value(row, ["wins", "team_wins", "w", "win"]) 
            losses = self._first_value(row, ["losses", "team_losses", "l", "loss"])
            games = self._first_value(row, ["games", "gp", "g"])

            if wins is not None and losses is not None and (wins + losses) > 0:
                win_pct = wins / (wins + losses)
                ctx = (win_pct - 0.5) * 2.0  # -1..1 around league average
                raw_score += 0.8 * ctx
                breakdown["team_context"] = round(0.8 * ctx, 4)

            if games is not None:
                availability = min(max(games / 82.0, 0.0), 1.0)
                avail_bonus = (availability - 0.85) * 1.5
                raw_score += avail_bonus
                breakdown["availability"] = round(avail_bonus, 4)

            # convert to 0-100 scale with smoother tail behavior
            final_score = 100.0 / (1.0 + math.exp(-raw_score / 3.0))

            player_id = self._player_id(row)
            scored.append(MVPResult(player_id=player_id, score=round(final_score, 2), breakdown=breakdown))

        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:top_n]

    def _load_and_merge(self, csv_paths: Sequence[str | Path]) -> List[Dict[str, str]]:
        tables = [self._read_csv(Path(path)) for path in csv_paths]
        tables = [t for t in tables if t]
        if not tables:
            return []

        merged = tables[0]
        for table in tables[1:]:
            merged = self._outer_merge(merged, table)
        return merged

    def _read_csv(self, path: Path) -> List[Dict[str, str]]:
        with path.open("r", newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def _outer_merge(self, left: List[Dict[str, str]], right: List[Dict[str, str]]) -> List[Dict[str, str]]:
        join_cols = [c for c in self.id_columns if c in left[0] and c in right[0]]
        if not join_cols:
            # fallback: concatenate if no join key overlap
            return left + right

        index: Dict[tuple, Dict[str, str]] = {}
        for row in left:
            key = tuple(row.get(c, "") for c in join_cols)
            index[key] = dict(row)

        for row in right:
            key = tuple(row.get(c, "") for c in join_cols)
            if key in index:
                index[key].update({k: v for k, v in row.items() if v not in (None, "")})
            else:
                index[key] = dict(row)

        return list(index.values())

    def _numeric_columns(self, rows: List[Dict[str, str]]) -> List[str]:
        cols = set()
        for row in rows:
            cols.update(row.keys())

        out = []
        for col in cols:
            if col in self.id_columns:
                continue
            values = [r.get(col, "") for r in rows if r.get(col, "") not in ("", None)]
            if values and all(self._is_number(v) for v in values):
                out.append(col)
        return sorted(out)

    def _column_stats(self, rows: List[Dict[str, str]], cols: Iterable[str]) -> Dict[str, tuple[float, float]]:
        stats: Dict[str, tuple[float, float]] = {}
        for col in cols:
            values = [float(r.get(col, 0) or 0) for r in rows]
            mean = sum(values) / len(values)
            variance = sum((v - mean) ** 2 for v in values) / len(values)
            std = math.sqrt(variance)
            stats[col] = (mean, std)
        return stats

    def _column_weight(self, column: str) -> float:
        c = column.lower().strip()

        if c in NEGATIVE_HINTS or any(token in c for token in ["tov", "turnover", "foul", "loss"]):
            return -0.9

        if c in POSITIVE_HINTS:
            # advanced metrics slightly amplified.
            if c in {"ws", "bpm", "vorp", "raptor", "rpm", "per", "pie"}:
                return 1.35
            return 1.0

        # neutral fallback so unknown but numeric stats still contribute.
        return 0.55

    def _player_id(self, row: Dict[str, str]) -> str:
        for key in ("player", "name", "player_name"):
            if row.get(key):
                season = row.get("season", "")
                return f"{row[key]} ({season})" if season else row[key]

        return "Unknown Player"

    def _first_value(self, row: Dict[str, str], keys: Sequence[str]) -> float | None:
        for key in keys:
            value = row.get(key)
            if value is None or value == "":
                continue
            if self._is_number(value):
                return float(value)
        return None

    @staticmethod
    def _is_number(value: str) -> bool:
        try:
            float(value)
            return True
        except (TypeError, ValueError):
            return False

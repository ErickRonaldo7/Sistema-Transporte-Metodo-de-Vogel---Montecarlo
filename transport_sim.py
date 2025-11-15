import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Tuple, List, Dict, Optional

# ---------------------------
# Helpers for truncated normal
# ---------------------------


def truncated_normal(mu: float, sigma: float, size: int, k: float = 3.0, rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """
    Draws samples from N(mu, sigma^2) and truncates to [max(0, mu-k*sigma), mu+k*sigma].
    """
    if rng is None:
        rng = np.random.default_rng()
    raw = rng.normal(loc=mu, scale=sigma, size=size)
    low = max(0.0, mu - k * sigma)
    high = mu + k * sigma
    return np.clip(raw, low, high)

# ---------------------------
# Balancing strategies
# ---------------------------


def balance_supply_demand(supply: np.ndarray, demand: np.ndarray, mode: str = "dummy", tol: float = 1e-6):
    """
    Balance supply and demand for a transportation problem.
    mode="dummy": add a dummy row or column with cost 0.
    mode="scale": scale demand (or supply) by alpha = sum(s)/sum(d).
    Returns: balanced supply, balanced demand, info dict with 'mode','gap','alpha' (if used) and 'dummy_type'
    """
    s_sum = float(np.sum(supply))
    d_sum = float(np.sum(demand))
    gap = s_sum - d_sum
    info = {"mode": mode, "gap": gap, "alpha": None, "dummy_type": None}

    if abs(gap) <= tol:
        return supply.copy(), demand.copy(), info

    if mode == "dummy":
        if gap > 1e-9:
            # supply > demand: add dummy demand
            demand_bal = np.append(demand, s_sum - d_sum)
            supply_bal = supply.copy()
            info["dummy_type"] = "demand"
        else:
            # demand > supply: add dummy supply
            supply_bal = np.append(supply, d_sum - s_sum)
            demand_bal = demand.copy()
            info["dummy_type"] = "supply"
        return supply_bal, demand_bal, info

    elif mode == "scale":
        if d_sum > 0:
            alpha = s_sum / d_sum
            info["alpha"] = alpha
            demand_bal = demand * alpha
            return supply.copy(), demand_bal, info
        else:
            return balance_supply_demand(supply, demand, mode="dummy", tol=tol)

    else:
        raise ValueError("Unknown balance mode. Use 'dummy' or 'scale'.")

# ---------------------------
# Metodo de Vogel o Metodo de las penalizaciones
# ---------------------------


def vogel(costs: np.ndarray, supply: np.ndarray, demand: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Vogel's Approximation Method to get an initial feasible solution.
    Returns: allocation matrix X and total cost.
    """
    costs = np.array(costs, dtype=float)
    supply = np.array(supply, dtype=float)
    demand = np.array(demand, dtype=float)

    m, n = costs.shape
    if m != supply.size or n != demand.size:
        raise ValueError(
            "Cost matrix shape does not match supply/demand sizes.")

    X = np.zeros_like(costs)
    active_rows = np.ones(m, dtype=bool)
    active_cols = np.ones(n, dtype=bool)

    s = supply.copy()
    d = demand.copy()

    while np.any(s > 1e-12) and np.any(d > 1e-12):
        # Compute penalties
        row_penalties = np.full(m, -np.inf)
        col_penalties = np.full(n, -np.inf)

        # Row penalties
        for i in range(m):
            if not active_rows[i]:
                continue
            row_costs = costs[i, active_cols]
            if row_costs.size >= 2:
                sorted_row = np.partition(row_costs, 1)[:2]
                row_penalties[i] = sorted_row[1] - sorted_row[0]
            elif row_costs.size == 1:
                row_penalties[i] = row_costs[0]

        # Column penalties
        for j in range(n):
            if not active_cols[j]:
                continue
            col_costs = costs[active_rows, j]
            if col_costs.size >= 2:
                sorted_col = np.partition(col_costs, 1)[:2]
                col_penalties[j] = sorted_col[1] - sorted_col[0]
            elif col_costs.size == 1:
                col_penalties[j] = col_costs[0]

        max_row_pen = np.max(row_penalties)
        max_col_pen = np.max(col_penalties)

        if max_row_pen >= max_col_pen:
            i = int(np.argmax(row_penalties))
            j_candidates = np.where(active_cols)[0]
            j = j_candidates[np.argmin(costs[i, j_candidates])]
        else:
            j = int(np.argmax(col_penalties))
            i_candidates = np.where(active_rows)[0]
            i = i_candidates[np.argmin(costs[i_candidates, j])]

        qty = min(s[i], d[j])
        if qty < 0:
            qty = 0.0
        X[i, j] += qty
        s[i] -= qty
        d[j] -= qty

        if s[i] <= 1e-12:
            active_rows[i] = False
        if d[j] <= 1e-12:
            active_cols[j] = False

        if not (np.any(active_rows) and np.any(active_cols)):
            break

    total_cost = float(np.sum(X * costs))
    return X, total_cost

# ---------------------------
# Proceso de simulación Monte Carlo
# ---------------------------


@dataclass
class ScenarioParams:
    supply_mu: List[float]
    supply_sigma: List[float]
    demand_mu: List[float]
    demand_sigma: List[float]
    costs: List[List[float]]
    trunc_k: float = 3.0
    balance_mode: str = "dummy"  # 'dummy' or 'scale'


def run_monte_carlo(n_runs: int, seed: int, params: ScenarioParams) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    m = len(params.supply_mu)
    n = len(params.demand_mu)
    costs = np.array(params.costs, dtype=float)
    records = []

    for sim in range(1, n_runs + 1):
        supply = np.array([
            truncated_normal(
                params.supply_mu[i], params.supply_sigma[i], 1, k=params.trunc_k, rng=rng)[0]
            for i in range(m)
        ])
        demand = np.array([
            truncated_normal(
                params.demand_mu[j], params.demand_sigma[j], 1, k=params.trunc_k, rng=rng)[0]
            for j in range(n)
        ])

        s_bal, d_bal, info = balance_supply_demand(
            supply, demand, mode=params.balance_mode)

        costs_eff = costs.copy()
        if info["mode"] == "dummy" and info["dummy_type"] == "supply":
            costs_eff = np.vstack(
                [costs_eff, np.zeros((1, costs_eff.shape[1]))])
        elif info["mode"] == "dummy" and info["dummy_type"] == "demand":
            costs_eff = np.hstack(
                [costs_eff, np.zeros((costs_eff.shape[0], 1))])

        X, total_cost = vogel(costs_eff, s_bal, d_bal)

        X_orig = X[:m, :n]
        rec = {
            "sim": sim,
            "total_cost": total_cost,
            "gap_before": info["gap"],
            "balance_mode": info["mode"],
            "dummy_type": info["dummy_type"],
            "alpha": info["alpha"],
        }
        for i in range(m):
            for j in range(n):
                rec[f"x_{i}{j}"] = X_orig[i, j]
        records.append(rec)

    return pd.DataFrame.from_records(records)


def summarize_results(df: pd.DataFrame) -> Dict[str, float]:
    desc = df["total_cost"].describe(percentiles=[0.05, 0.5, 0.95])
    return {
        "count": float(desc["count"]),
        "mean": float(desc["mean"]),
        "std": float(desc["std"]) if not np.isnan(desc["std"]) else 0.0,
        "p05": float(desc["5%"]),
        "p50": float(desc["50%"]),
        "p95": float(desc["95%"]),
        "min": float(desc["min"]),
        "max": float(desc["max"]),
    }

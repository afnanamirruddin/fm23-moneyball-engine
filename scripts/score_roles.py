"""Role scores, recruitment shortlist and sell flags (rules: docs/METHODOLOGY.md).
Usage: python scripts/score_roles.py  (run parse_fm.py first)
Outputs in reports/: role_scores.csv, recruitment_targets.csv, sell_flags.csv, top_targets_mes.png
"""
import re
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)  # 117-col CSVs; harmless
sys.stdout.reconfigure(encoding="utf-8")  # player names (Ilić, Šeško) crash cp1252 consoles

ROOT = Path(__file__).resolve().parent.parent
DATA, REPORTS = ROOT / "data", ROOT / "reports"
MIN_MINS = 450
MIN_TARGET_PCT = 60      # shortlist floor so cheap-but-weak players can't top MES
POOR_FIT_MIN_AGE = 24    # players 23 or younger are prospects, never flagged as poor fit
TRANSFER_BUDGET, WAGE_BUDGET_PW = 300e6, 6e6

# Approved 2026-12-07 — keep in sync with docs/METHODOLOGY.md. Negative = lower is better.
ROLES = {
    "SK-Su":  ({"GK"}, {"xgp_per90": 30, "pas_pct": 20, "sv_pct": 15, "ps_c_per90": 15,
                        "pr_passes_per90": 10, "con_per90": -10}),
    "BPD-Co": ({"DC"}, {"pr_passes_per90": 20, "pas_pct": 15, "int_per90": 15, "hdrs_w_per90": 10,
                        "hdr_pct": 10, "tck_r": 10, "clr_per90": 5, "blk_per90": 5, "poss_lost_per90": -10}),
    "WCB-Su": ({"DC"}, {"tck_per90": 15, "int_per90": 15, "pr_passes_per90": 15, "tck_r": 10,
                        "hdrs_w_per90": 10, "drb_per90": 10, "pres_c_per90": 10, "pas_pct": 10, "cr_c_per90": 5}),
    "DM-De":  ({"DM"}, {"int_per90": 20, "tck_per90": 15, "poss_won_per90": 15, "pas_pct": 15,
                        "tck_r": 10, "pres_c_per90": 10, "hdrs_w_per90": 5, "poss_lost_per90": -10}),
    # Segundo Volante plays from the DM strata only (M (C)-only players don't qualify)
    "VOL-At": ({"DM"}, {"xg_per90": 20, "pres_c_per90": 15, "shot_per90": 10, "op_kp_per90": 10,
                              "pr_passes_per90": 10, "poss_won_per90": 10, "xa_per90": 10, "dist_per90": 10,
                              "drb_per90": 5}),
    "CWB-At": ({"WBL", "WBR", "DL", "DR", "ML", "MR"},
               {"xa_per90": 20, "cr_c_per90": 15, "drb_per90": 15, "pr_passes_per90": 10, "ch_c_per90": 10,
                "sprints_per90": 10, "pres_c_per90": 10, "cr_c_per_a": 5, "tck_per90": 5}),
    "SS-At":  ({"AML", "AMC", "AMR", "STC"},
               {"xg_per90": 25, "pres_c_per90": 15, "gls_per90": 10, "sht_per90": 10, "xg_per_shot_pct": 10,
                "xa_per90": 10, "ch_c_per90": 10, "drb_per90": 10}),
    "AF-At":  ({"STC"}, {"xg_per90": 25, "gls_per90": 15, "conv_pct": 10, "sht_per90": 10,
                         "xg_per_shot_pct": 10, "sprints_per90": 10, "pres_c_per90": 10, "drb_per90": 10}),
}


def positions(pos):
    """FM 'D/WB (R), DM, AM (LC)' -> {'DR','WBR','DM','AML','AMC'}."""
    out = set()
    for tok in re.split(r",\s*(?![^()]*\))", str(pos)):
        m = re.match(r"\s*([A-Z/]+)\s*(?:\(([RLC]+)\))?", tok)
        if m:
            for p in m[1].split("/"):
                out |= {p + s for s in m[2]} if m[2] else {p}
    return out


def score(df):
    rows = []
    for role, (_, w) in ROLES.items():
        pool = role_pool(df, role)
        if len(pool) < 2:
            continue
        stats = pool[list(w)]
        z = ((stats - stats.mean()) / stats.std(ddof=0)).fillna(0)  # missing -> pool mean
        s = (z * pd.Series(w)).sum(axis=1) / 100
        rows.append(pool[["uid", "source"]].assign(role=role, role_score=s.round(3),
                                                   role_pct=(s.rank(pct=True) * 100).round(1),
                                                   pool_size=len(pool)))
    return pd.concat(rows)


def load():
    """Squad + scouting clean CSVs with source, pos_set and cost columns."""
    df = pd.concat({s: pd.read_csv(DATA / f"{s}_clean.csv") for s in ("squad", "scouting")},
                   names=["source"]).reset_index(level=0).reset_index(drop=True).copy()
    missing = {c for _, w in ROLES.values() for c in w} - set(df.columns)
    assert not missing, f"weight columns missing from CSV: {missing}"
    df["pos_set"] = df["position"].map(positions)
    df["cost_fee"] = df["transfer_value_mid"].fillna(df["asking_price_mid"])
    df["cost_m"] = (df["cost_fee"] + df["wage_per_week"] * 52) / 1e6
    return df


def role_pool(df, role):
    """Players eligible for `role` with enough minutes."""
    elig = ROLES[role][0]
    return df[(df["mins"] >= MIN_MINS) & df["pos_set"].map(lambda s: bool(s & elig))]


def stat_pct(pool, player, role):
    """Player's per-stat percentile (0-100) vs the role pool; works for players outside the pool.
    Negative-weight stats are inverted so higher = better."""
    out = {}
    for c, w in ROLES[role][1].items():
        v = player[c]
        p = (pool[c].dropna() <= v).mean() * 100 if pd.notna(v) else float("nan")
        out[c] = 100 - p if w < 0 else p
    return pd.Series(out)


def md_table(d):
    """DataFrame -> GitHub markdown table (avoids a tabulate dependency)."""
    if d.empty:
        return "_None._"
    def fmt(v):
        if pd.isna(v):
            return ""
        if isinstance(v, float):
            return f"{v:,.0f}" if v.is_integer() else f"{v:,.1f}"
        return str(v)
    rows = [" | ".join(map(str, d.columns)), " | ".join("---" for _ in d.columns)]
    rows += [" | ".join(fmt(v) for v in r) for r in d.itertuples(index=False)]
    return "\n".join(f"| {r} |" for r in rows)


def _self_check():
    assert positions("D/WB (R), DM, AM (LC)") == {"DR", "WBR", "DM", "AML", "AMC"}
    assert positions("GK") == {"GK"} and positions("DM, M (C)") == {"DM", "MC"}
    assert all(sum(abs(v) for v in w.values()) == 100 for _, w in ROLES.values())


def main():
    _self_check()
    REPORTS.mkdir(exist_ok=True)
    df = load()
    eligible = df[df["mins"] >= MIN_MINS]
    print(f"Evaluated (>= {MIN_MINS} mins): {len(eligible)}  |  insufficient data: {(df['mins'] < MIN_MINS).sum() + df['mins'].isna().sum()}")

    info = ["uid", "source", "name", "age", "position", "club", "mins", "wage_per_week", "cost_fee", "cost_m"]
    scores = score(eligible).merge(df[info], on=["uid", "source"])
    scores.sort_values(["role", "role_pct"], ascending=[True, False]).to_csv(REPORTS / "role_scores.csv", index=False)

    # Recruitment: scouting pool, age 18-24, priced. Contract (<12m) rule skipped: no expiry column in export.
    t = scores[(scores["source"] == "scouting") & scores["age"].between(18, 24) & scores["cost_fee"].notna()
               & (scores["role_pct"] >= MIN_TARGET_PCT)].copy()
    t["mes"] = (t["role_pct"] / t["cost_m"]).round(3)
    t = t.sort_values("mes", ascending=False).groupby("role").head(10)
    t.sort_values(["role", "mes"], ascending=[True, False]).to_csv(REPORTS / "recruitment_targets.csv", index=False)
    unpriced = scores[(scores["source"] == "scouting") & scores["cost_fee"].isna()]["name"].nunique()

    # Sell flags: squad only, using each player's best eligible role.
    sq = scores[scores["source"] == "squad"]
    best = sq.loc[sq.groupby("uid")["role_pct"].idxmax()].copy()
    best["wage_pct_squad"] = (best["wage_per_week"].rank(pct=True) * 100).round(1)
    best["flag_aging_low_output"] = (best["age"] >= 28) & (best["role_pct"] < 35)
    best["overpaid_gap"] = best["wage_pct_squad"] - best["role_pct"] >= 25  # contract half of rule skipped
    best["flag_poor_fit"] = (best["role_pct"] < 40) & (best["age"] >= POOR_FIT_MIN_AGE)
    best["flagged"] = best["flag_aging_low_output"] | best["flag_poor_fit"]
    best.rename(columns={"role": "best_role", "role_pct": "best_role_pct"}).sort_values(
        ["flagged", "best_role_pct"], ascending=[False, True]).to_csv(REPORTS / "sell_flags.csv", index=False)

    # Chart: top 15 targets by MES (single series -> one hue, role named in the label)
    top = t.sort_values("mes", ascending=False).drop_duplicates("uid").head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh([f"{n} ({r}, {a:.0f})" for n, r, a in zip(top["name"], top["role"], top["age"])],
            top["mes"], color="#2a6fdb", height=0.6)
    for y, (v, c) in enumerate(zip(top["mes"], top["cost_m"])):
        ax.text(v, y, f"  {v:.2f}  (£{c:.0f}M)", va="center", fontsize=8, color="#333")
    ax.set_xlabel("Moneyball Efficiency Score (role percentile per £M of fee + annual wage)")
    ax.set_title("Top 15 recruitment targets, age 18-24", loc="left", fontsize=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e5e5"); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(REPORTS / "top_targets_mes.png", dpi=150)

    print(f"Squad wages: £{df.loc[df.source == 'squad', 'wage_per_week'].sum():,.0f} p/w vs budget £{WAGE_BUDGET_PW:,.0f}")
    print(f"Scouts unpriced (Not for Sale, no asking price) excluded from MES: {unpriced}")
    print(f"Squad flagged for sale: {best['flagged'].sum()} / {len(best)}  |  overpaid gap (contract unchecked): {best['overpaid_gap'].sum()}")
    print("SKIPPED: contract-expiry rules (no Expires column in export)")
    print("\nTop 10 by MES:")
    print(t.sort_values("mes", ascending=False).head(10)[["name", "role", "age", "club", "role_pct", "cost_m", "mes"]].to_string(index=False))


if __name__ == "__main__":
    main()

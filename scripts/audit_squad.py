"""Squad audit: best XI, weakest positions, Sell / Loan Out lists.
Usage: python scripts/audit_squad.py
Outputs: reports/squad_audit.md, reports/squad_matrix.png (re-runs score_roles first)
"""
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

import score_roles as sr

# Tactic slots, left to right per line. Side rules: CWB needs that flank's position,
# WCB needs that foot (left WCB = strong left foot, right WCB = strong right foot). SS sides are labels only.
SLOTS = [("SK-Su", None), ("WCB-Su", "L"), ("BPD-Co", None), ("WCB-Su", "R"),
         ("CWB-At", "L"), ("DM-De", None), ("VOL-At", None), ("CWB-At", "R"),
         ("SS-At", "L"), ("SS-At", "R"), ("AF-At", None)]
SIDE_POS = {"L": {"WBL", "DL", "ML"}, "R": {"WBR", "DR", "MR"}}
SIDE_FOOT = {"L": {"Left", "Left Only", "Either"}, "R": {"Right", "Right Only", "Either"}}
PROSPECT_MAX_AGE = sr.POOR_FIT_MIN_AGE - 1
SIGN_MARGIN = 5  # a signing must beat the current starter by >= 5 role-percentile points (same as compare.py)
COLORS = {"Keep": "#9aa3ad", "Sell": "#d0453a", "Loan Out": "#2a6fdb"}


def fits_slot(c, role, side):
    """Rows of `c` (role scores + pos_set + preferred_foot) that can play this slot."""
    c = c[c["role"] == role]
    if role == "CWB-At":
        return c[c["pos_set"].map(lambda s: bool(s & SIDE_POS[side]))]
    if role == "WCB-Su":
        return c[c["preferred_foot"].isin(SIDE_FOOT[side])]
    return c


def best_xi(cands):
    """Optimal assignment: the XI with the highest total role percentile (each player in at most one slot).
    Returns {slot_index: (uid, role_pct)}; a slot nobody can play is left out."""
    uids = list(dict.fromkeys(cands["uid"]))
    row = {u: i for i, u in enumerate(uids)}
    m = np.full((len(uids), len(SLOTS)), -1e3)  # -1e3 = can't play this slot
    for j, (role, side) in enumerate(SLOTS):
        for r in fits_slot(cands, role, side).itertuples():
            m[row[r.uid], j] = r.role_pct
    rows, cols = linear_sum_assignment(m, maximize=True)
    return {j: (uids[i], m[i, j]) for i, j in zip(rows, cols) if m[i, j] >= 0}


def _self_check():
    # Greedy would put A at VOL (100) and leave DM to B (61); optimal is A at DM (99) + C at VOL (94).
    c = pd.DataFrame({"uid": [1, 1, 2, 3], "role": ["VOL-At", "DM-De", "DM-De", "VOL-At"],
                      "role_pct": [100, 99, 61, 94], "pos_set": [{"DM"}] * 4, "preferred_foot": ["Right"] * 4})
    xi = best_xi(c)
    dm, vol = SLOTS.index(("DM-De", None)), SLOTS.index(("VOL-At", None))
    assert xi[dm][0] == 1 and xi[vol][0] == 3, xi


def buy_plan(xi_df, targets, fee_room, wage_room):
    """One signing per XI slot, weakest slot first: the best-MES target that beats the starter by
    SIGN_MARGIN and still fits the remaining fee and wage budgets."""
    picks, used = [], set()
    for i in xi_df.sort_values("role_pct", na_position="first").index:
        role, side = SLOTS[i]
        start = xi_df.at[i, "role_pct"]
        c = fits_slot(targets, role, side)
        c = c[(c["role_pct"] >= (0 if pd.isna(start) else start) + SIGN_MARGIN) & ~c["uid"].isin(used)
              & (c["cost_fee"] <= fee_room) & (c["wage_per_week"] <= wage_room)]
        if c.empty:
            continue
        t = c.sort_values("mes", ascending=False).iloc[0]
        fee_room -= t["cost_fee"]
        wage_room -= t["wage_per_week"]
        used.add(t["uid"])
        picks.append({"slot": xi_df.at[i, "slot"], "replaces": f"{xi_df.at[i, 'player']} ({start:.0f})"
                      if pd.notna(start) else "— EMPTY —", "target": t["name"], "club": t["club"],
                      "age": t["age"], "foot": t["preferred_foot"], "role_pct": t["role_pct"],
                      "gain": t["role_pct"] - (0 if pd.isna(start) else start),
                      "fee £M": t["cost_fee"] / 1e6, "wage £/wk": t["wage_per_week"], "mes": t["mes"]})
    return pd.DataFrame(picks)


def main():
    _self_check()
    sr.main()  # refresh role_scores / sell_flags from the latest clean CSVs
    print("\n--- squad audit ---")
    df = sr.load()
    squad = df[df["source"] == "squad"].set_index("uid")
    all_scores = pd.read_csv(sr.REPORTS / "role_scores.csv")
    all_scores = all_scores.merge(df[["uid", "source", "pos_set", "preferred_foot"]], on=["uid", "source"])
    scores = all_scores[all_scores["source"] == "squad"]
    flags = pd.read_csv(sr.REPORTS / "sell_flags.csv").set_index("uid")

    at_club = squad["club"].eq("Man Utd")
    cands = scores[scores["uid"].map(at_club)]
    xi = best_xi(cands)

    xi_rows = []
    for i, (role, side) in enumerate(SLOTS):
        label = f"{role} ({side})" if side else role
        uid, pct = xi.get(i, (None, float("nan")))
        xi_rows.append({"slot": label, "player": squad.at[uid, "name"] if uid else "— EMPTY —",
                        "age": squad.at[uid, "age"] if uid else None,
                        "foot": squad.at[uid, "preferred_foot"] if uid else None, "role_pct": pct})
    xi_df = pd.DataFrame(xi_rows)
    weakest = xi_df.sort_values("role_pct", na_position="first").head(3)

    flags["status"] = "Keep"
    flags.loc[flags["flagged"], "status"] = "Sell"
    prospect_low = (flags["age"] <= PROSPECT_MAX_AGE) & (flags["best_role_pct"] < 40)
    flags.loc[prospect_low, "status"] = "Loan Out"  # includes prospects already out on loan (see club column)
    # Prospects at the club who haven't reached the minutes threshold: loan them for game time.
    unplayed = squad[at_club & squad["age"].between(18, PROSPECT_MAX_AGE)
                     & (squad["mins"].fillna(0) < sr.MIN_MINS)]

    sell = flags[flags["status"] == "Sell"]
    loan = flags[flags["status"] == "Loan Out"]
    wages = squad["wage_per_week"].sum()

    # January buy plan: recruitment-eligible scouts (18-24, >= target floor, priced), one upgrade per XI slot.
    targets = all_scores[(all_scores["source"] == "scouting") & all_scores["age"].between(18, 24)
                         & all_scores["cost_fee"].notna() & (all_scores["role_pct"] >= sr.MIN_TARGET_PCT)].copy()
    targets["mes"] = targets["role_pct"] / targets["cost_m"]
    buys = buy_plan(xi_df, targets, sr.TRANSFER_BUDGET, sr.WAGE_BUDGET_PW - wages)
    sale_income = squad.loc[sell.index, "transfer_value_mid"].sum()
    wage_freed = squad.loc[sell.index, "wage_per_week"].sum()
    fee_spent = buys["fee £M"].sum() * 1e6 if len(buys) else 0
    wage_added = buys["wage £/wk"].sum() if len(buys) else 0

    # Chart
    fig, ax = plt.subplots(figsize=(10, 6.5))
    wmax = flags["wage_per_week"].max()
    for status, g in flags.groupby("status"):
        ax.scatter(g["age"], g["best_role_pct"], s=40 + 900 * g["wage_per_week"] / wmax,
                   color=COLORS[status], alpha=0.75, edgecolor="white", linewidth=2, label=status)
    to_label = flags[flags["status"] != "Keep"].sort_values(["age", "best_role_pct"])
    for n, (_, r) in enumerate(to_label.iterrows()):  # alternate above/below so neighbours don't collide
        ax.annotate(f"{r['name']} ({r['best_role']})", (r["age"], r["best_role_pct"]),
                    xytext=(8, 6 if n % 2 == 0 else -12), textcoords="offset points", fontsize=8, color="#333")
    ax.axhline(35, color="#ccc", lw=1, ls="--"); ax.axvline(27.5, color="#ccc", lw=1, ls="--")
    ax.set_xlabel("Age"); ax.set_ylabel("Best tactical role percentile (0-100)")
    ax.set_title("Squad matrix: age vs role output (bubble size = weekly wage)", loc="left")
    for h in ax.legend(title="Recommendation", frameon=False).legend_handles:
        h.set_sizes([80])
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(sr.REPORTS / "squad_matrix.png", dpi=150)

    def table(d, cols):
        return sr.md_table(d[cols])

    md = f"""# Squad Audit — Manchester United ({date.today():%d %b %Y})

![Squad matrix](squad_matrix.png)

## Headline
- Players registered: **{len(squad)}** · scored (≥{sr.MIN_MINS} mins): **{len(flags)}** · at club: **{at_club.sum()}**
- Weekly wages: **£{wages:,.0f}** of £{sr.WAGE_BUDGET_PW:,.0f} budget (**£{sr.WAGE_BUDGET_PW - wages:,.0f}** headroom)
- Recommended: **{len(sell)} Sell**, **{len(loan) + len(unplayed)} Loan Out**

## Best XI (current tactic, at-club players only)
{sr.md_table(xi_df)}

## Top 3 weakest XI positions — recruitment priorities
{chr(10).join(f"{n}. **{r.slot}** — {r.player} ({r.role_pct:.1f} pct)" if pd.notna(r.role_pct) else f"{n}. **{r.slot}** — no eligible player" for n, r in enumerate(weakest.itertuples(), 1))}

Run `python scripts/scout.py <ROLE>` for each to build a shortlist.

## Sell
Triggers: age ≥28 and best role < 35th pct, or best role < 40th pct at age ≥{sr.POOR_FIT_MIN_AGE}.
{table(sell.reset_index(), ["name", "age", "club", "best_role", "best_role_pct", "wage_per_week", "flag_aging_low_output", "flag_poor_fit"])}

## Loan Out
Prospects (≤{PROSPECT_MAX_AGE}) below the 40th percentile in their best role:
{table(loan.reset_index(), ["name", "age", "club", "best_role", "best_role_pct", "mins"])}

Prospects (18–{PROSPECT_MAX_AGE}) at the club with < {sr.MIN_MINS} league minutes — need game time:
{table(unplayed.reset_index(), ["name", "age", "position", "mins"])}

## Watch list — overpaid vs output (contract length unknown)
{table(flags[flags["overpaid_gap"]].reset_index(), ["name", "age", "best_role", "best_role_pct", "wage_per_week", "wage_pct_squad"])}

## Transfer window — Buy plan
One signing per XI slot (weakest first): best Moneyball Efficiency Score among scouts aged 18–24 at ≥{sr.MIN_TARGET_PCT}th pct
who beat the current starter by ≥{SIGN_MARGIN} points, within the remaining fee and wage budget. WCB side = matching strong foot.
{sr.md_table(buys)}

## Window balance
| | Amount |
| --- | --- |
| Fees spent | £{fee_spent / 1e6:,.1f}M of £{sr.TRANSFER_BUDGET / 1e6:,.0f}M |
| Wages added | £{wage_added:,.0f}/wk of £{sr.WAGE_BUDGET_PW - wages:,.0f}/wk headroom |
| Sale income (Sell list, value mid-point) | £{sale_income / 1e6:,.1f}M |
| Wages freed by sales | £{wage_freed:,.0f}/wk |
| **Net spend** | **£{(fee_spent - sale_income) / 1e6:,.1f}M** |

> Skipped: contract-expiry rules (no `Expires` column in the export).
"""
    (sr.REPORTS / "squad_audit.md").write_text(md, encoding="utf-8")
    print(xi_df.to_string(index=False))
    print("\nBuy plan:\n" + (buys.to_string(index=False) if len(buys) else "none"))
    print(f"\nWeakest: {', '.join(weakest['slot'])} | Sell {len(sell)} | Loan {len(loan) + len(unplayed)}")
    print("Wrote reports/squad_audit.md, reports/squad_matrix.png")


if __name__ == "__main__":
    main()

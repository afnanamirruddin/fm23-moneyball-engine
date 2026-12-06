"""Squad audit: best XI, weakest positions, Sell / Loan Out lists.
Usage: python scripts/audit_squad.py
Outputs: reports/squad_audit.md, reports/squad_matrix.png (re-runs score_roles first)
"""
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import score_roles as sr

# Tactic slots, left to right per line. Side only restricts CWBs (L needs a left-sided WB/D/M).
SLOTS = [("SK-Su", None), ("WCB-Su", "L"), ("BPD-Co", None), ("WCB-Su", "R"),
         ("CWB-At", "L"), ("DM-De", None), ("VOL-At", None), ("CWB-At", "R"),
         ("SS-At", "L"), ("SS-At", "R"), ("AF-At", None)]
SIDE_POS = {"L": {"WBL", "DL", "ML"}, "R": {"WBR", "DR", "MR"}}
PROSPECT_MAX_AGE = sr.POOR_FIT_MIN_AGE - 1
COLORS = {"Keep": "#9aa3ad", "Sell": "#d0453a", "Loan Out": "#2a6fdb"}


def best_xi(cands):
    """Greedy: fill the highest role-percentile (player, slot) pairs first.
    shortcut: greedy, not optimal assignment; upgrade to scipy linear_sum_assignment if XIs look odd."""
    pairs = []
    for i, (role, side) in enumerate(SLOTS):
        c = cands[cands["role"] == role]
        if role == "CWB-At":
            c = c[c["pos_set"].map(lambda s: bool(s & SIDE_POS[side]))]
        pairs += [(r.role_pct, i, r.uid) for r in c.itertuples()]
    xi, used = {}, set()
    for pct, i, uid in sorted(pairs, reverse=True):
        if i not in xi and uid not in used:
            xi[i] = (uid, pct)
            used.add(uid)
    return xi


def main():
    sr.main()  # refresh role_scores / sell_flags from the latest clean CSVs
    print("\n--- squad audit ---")
    df = sr.load()
    squad = df[df["source"] == "squad"].set_index("uid")
    scores = pd.read_csv(sr.REPORTS / "role_scores.csv").query("source == 'squad'")
    flags = pd.read_csv(sr.REPORTS / "sell_flags.csv").set_index("uid")

    at_club = squad["club"].eq("Man Utd")
    cands = scores[scores["uid"].map(at_club)].assign(pos_set=lambda d: d["uid"].map(squad["pos_set"]))
    xi = best_xi(cands)

    xi_rows = []
    for i, (role, side) in enumerate(SLOTS):
        label = f"{role} ({side})" if side else role
        uid, pct = xi.get(i, (None, float("nan")))
        xi_rows.append({"slot": label, "player": squad.at[uid, "name"] if uid else "— EMPTY —",
                        "age": squad.at[uid, "age"] if uid else None, "role_pct": pct})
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

> Skipped: contract-expiry rules (no `Expires` column in the export).
"""
    (sr.REPORTS / "squad_audit.md").write_text(md, encoding="utf-8")
    print(xi_df.to_string(index=False))
    print(f"\nWeakest: {', '.join(weakest['slot'])} | Sell {len(sell)} | Loan {len(loan) + len(unplayed)}")
    print("Wrote reports/squad_audit.md, reports/squad_matrix.png")


if __name__ == "__main__":
    main()

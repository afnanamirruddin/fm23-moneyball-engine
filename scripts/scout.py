"""Top-10 scouting dossier for one tactical role.
Usage: python scripts/scout.py VOL-At
Output: reports/scout_<ROLE>.md (reads reports/recruitment_targets.csv; run score_roles.py first)
"""
import sys
from datetime import date

import pandas as pd

import score_roles as sr


def dossier(role):
    path = sr.REPORTS / "recruitment_targets.csv"
    if not path.exists():
        sys.exit("reports/recruitment_targets.csv not found: run python scripts/score_roles.py first.")
    targets = pd.read_csv(path)
    t = targets[(targets["role"] == role) & (targets["role_pct"] >= sr.MIN_TARGET_PCT)]
    t = t.sort_values("mes", ascending=False).head(10)

    df = sr.load()
    pool = sr.role_pool(df, role)
    full = df.set_index("uid")
    weights = sr.ROLES[role][1]
    wage_room = sr.WAGE_BUDGET_PW - df.loc[df["source"] == "squad", "wage_per_week"].sum()

    lines = [f"# Scouting Dossier — {role} ({date.today():%d %b %Y})", "",
             f"Pool: {len(pool)} players with ≥{sr.MIN_MINS} mins · Filter: age 18–24, role ≥{sr.MIN_TARGET_PCT}th pct, priced · "
             f"Ranked by Moneyball Efficiency Score (role pct ÷ £M of fee + annual wage).", "",
             f"Weights: " + ", ".join(f"`{k}` {v}" for k, v in weights.items()), ""]
    if t.empty:
        lines.append("**No targets pass the filters for this role.** Widen the scouting export (more players in this position).")
        return "\n".join(lines), t

    summary = t.assign(fee_m=(t["cost_fee"] / 1e6).round(1), wage_k=(t["wage_per_week"] / 1e3).round(1),
                       foot=t["uid"].map(full["preferred_foot"]))  # WCB side = matching strong foot
    lines += ["## Shortlist", sr.md_table(summary[["name", "age", "club", "foot", "role_pct", "fee_m", "wage_k", "mes"]]
                                         .rename(columns={"fee_m": "fee £M", "wage_k": "wage £K/wk"})), ""]

    for n, r in enumerate(t.itertuples(), 1):
        s = full.loc[r.uid]
        ranked = sr.stat_pct(pool, s, role).dropna().sort_values(ascending=False)
        tv = (f"£{s['transfer_value_min'] / 1e6:.1f}M–£{s['transfer_value_max'] / 1e6:.1f}M"
              if pd.notna(s["transfer_value_min"]) else "Not for Sale (asking price used)")
        fits = [f"fee {'within' if r.cost_fee <= sr.TRANSFER_BUDGET else 'OVER'} £300M budget",
                f"wage {'fits' if r.wage_per_week <= wage_room else 'EXCEEDS'} £{wage_room:,.0f}/wk headroom"]
        lines += [f"## {n}. {r.name} — {r.club}",
                  f"- **Profile:** {r.age:.0f} yrs · {s['position']} · {s['nat']} · {s['preferred_foot']} foot · {s['personality']}",
                  f"- **Output:** {r.role_pct:.1f} role pct · {r.mins:,.0f} mins · Av Rat {s['av_rat']:.2f}",
                  f"- **Cost:** value {tv} · £{r.wage_per_week:,.0f}/wk · MES **{r.mes:.2f}** · {', '.join(fits)}",
                  f"- **Strengths:** " + ", ".join(f"`{k}` {v:.0f}" for k, v in ranked.head(3).items()),
                  f"- **Weaknesses:** " + ", ".join(f"`{k}` {v:.0f}" for k, v in ranked.tail(2).items()),
                  ""]
    lines.append("> Stat values are percentiles within the role pool (100 = best; lower-is-better stats inverted).")
    lines.append("> Contract expiry not in export — the <12-month rule was not applied.")
    return "\n".join(lines), t


def main():
    role = " ".join(sys.argv[1:]).strip()
    match = {r.lower(): r for r in sr.ROLES}.get(role.lower())
    if not match:
        sys.exit(f"Unknown role '{role}'. Choose one of: {', '.join(sr.ROLES)}")
    md, t = dossier(match)
    out = sr.REPORTS / f"scout_{match}.md"
    out.write_text(md, encoding="utf-8")
    print(t[["name", "age", "club", "role_pct", "cost_m", "mes"]].to_string(index=False) if len(t) else "No targets.")
    print(f"Wrote {out.relative_to(sr.ROOT)}")


if __name__ == "__main__":
    main()

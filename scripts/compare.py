"""Head-to-head: target vs current starter in one tactical role, with a SIGN / BACKUP ONLY / PASS verdict.
Usage: python scripts/compare.py "Luka Sučić vs Casemiro" [--role VOL-At]
Outputs: reports/compare.png, reports/compare.md (run score_roles.py first)
"""
import re
import sys
import unicodedata

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import score_roles as sr

SIGN_MARGIN = 5  # target must beat starter by >= 5 role-percentile points
MAX_SIGN_AGE = 30
RISKY_PERSONALITIES = {"Unambitious", "Temperamental", "Casual", "Slack", "Low Determination",
                       "Low Self-Belief", "Spineless", "Mercenary", "Unsporting", "Fickle"}
COLORS = ("#2a6fdb", "#e08a1e")  # target, starter


def norm(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()


def find(df, query):
    names = df["name"].map(norm)
    hits = df[names == norm(query)]
    if hits.empty:
        hits = df[names.str.contains(re.escape(norm(query)))]
    if len(hits) != 1:
        found = ", ".join(f"{r.name} ({r.club})" for r in hits.itertuples()) or "none"
        sys.exit(f"'{query}' matched {len(hits)} players: {found}. Use the full name.")
    return hits.iloc[0]


def pick_role(a, b, scores):
    """Role both can play where the target scores best; else the target's best role."""
    sa = scores[scores["uid"] == a["uid"]].set_index("role")["role_pct"]
    shared = [r for r, (elig, _) in sr.ROLES.items() if a["pos_set"] & elig and b["pos_set"] & elig]
    pool = [r for r in shared if r in sa] or list(sa.index) or shared
    if not pool:
        sys.exit(f"{a['name']} has no scored role. Pass --role explicitly.")
    return max(pool, key=lambda r: sa.get(r, -1))


def fmt_pct(p):
    return "n/a" if pd.isna(p) else f"{p:.1f}"


def verdict(a, b, pa, pb, headroom):
    reasons = []
    if pd.isna(pa):
        return "PASS", [f"{a['name']} has < {sr.MIN_MINS} mins or no eligible role — insufficient data."]
    delta = pa - (pb if pd.notna(pb) else 0)
    affordable = a["source"] == "squad" or (
        pd.notna(a["cost_fee"]) and a["cost_fee"] <= sr.TRANSFER_BUDGET and a["wage_per_week"] <= headroom)
    reasons.append(f"Role percentile {pa:.1f} vs {fmt_pct(pb)} ({delta:+.1f})." if pd.notna(pb)
                   else f"Role percentile {pa:.1f}; starter has no scored output.")
    if not affordable:
        reasons.append("Fee or wage exceeds budget / headroom (or player is unpriced).")
    if a["personality"] in RISKY_PERSONALITIES:
        reasons.append(f"Personality warning: {a['personality']}.")
    if 18 <= a["age"] <= 24:
        reasons.append("Age 18-24: resale upside.")
    if a["source"] == "squad":
        reasons.append("Already at the club: read SIGN as 'start him', BACKUP ONLY as 'bench'.")
    if not affordable or pa < sr.MIN_TARGET_PCT:
        return "PASS", reasons + ([f"Below {sr.MIN_TARGET_PCT}th-pct target floor."] if pa < sr.MIN_TARGET_PCT else [])
    if delta >= SIGN_MARGIN and a["age"] <= MAX_SIGN_AGE:
        return "SIGN", reasons + ["Clear upgrade on the current starter."]
    why = "Not a clear upgrade" if delta < SIGN_MARGIN else f"Upgrade but aged over {MAX_SIGN_AGE}"
    return "BACKUP ONLY", reasons + [f"{why} — useful depth."]


def _self_check():
    p = lambda **kw: pd.Series({"name": "X", "age": 22, "source": "scouting", "cost_fee": 30e6,
                                "wage_per_week": 50e3, "personality": "Balanced", **kw})
    room = 1e6
    assert verdict(p(), p(), 80, 70, room)[0] == "SIGN"
    assert verdict(p(), p(), 80, 76, room)[0] == "BACKUP ONLY"          # < 5-point margin
    assert verdict(p(age=31), p(), 90, 60, room)[0] == "BACKUP ONLY"   # upgrade but too old
    assert verdict(p(), p(), 55, 40, room)[0] == "PASS"                # below 60th-pct floor
    assert verdict(p(cost_fee=400e6), p(), 90, 40, room)[0] == "PASS"  # over budget
    assert verdict(p(), p(), float("nan"), 40, room)[0] == "PASS"      # unscored


def main():
    _self_check()
    usage = 'Usage: python scripts/compare.py "Target Name vs Current Starter" [--role VOL-At]'
    args = sys.argv[1:]
    role_arg = None
    if "--role" in args:
        i = args.index("--role")
        if i + 1 >= len(args):
            sys.exit(usage)
        role_arg, args = args[i + 1], args[:i] + args[i + 2:]
    parts = re.split(r"\s+vs\.?\s+", " ".join(args), flags=re.I)
    if len(parts) != 2:
        sys.exit(usage)

    df = sr.load()
    scores = pd.read_csv(sr.REPORTS / "role_scores.csv")
    a, b = find(df, parts[0]), find(df, parts[1])
    if role_arg:
        role = {r.lower(): r for r in sr.ROLES}.get(role_arg.lower()) or sys.exit(f"Unknown role {role_arg}")
    else:
        role = pick_role(a, b, scores)
    def role_pct(p):  # NaN when the player isn't scored in this role (< MIN_MINS or not eligible)
        hit = scores.loc[(scores["uid"] == p["uid"]) & (scores["role"] == role), "role_pct"]
        return hit.iloc[0] if len(hit) else float("nan")
    pa, pb = role_pct(a), role_pct(b)

    pool = sr.role_pool(df, role)
    sa, sb = sr.stat_pct(pool, a, role), sr.stat_pct(pool, b, role)
    headroom = sr.WAGE_BUDGET_PW - df.loc[df["source"] == "squad", "wage_per_week"].sum()
    call, reasons = verdict(a, b, pa, pb, headroom)

    # Chart: paired horizontal bars, one row per weighted stat (weight in the label)
    w = sr.ROLES[role][1]
    labels = [f"{c} ({v:+d})" for c, v in w.items()][::-1]
    y = range(len(labels))
    fig, ax = plt.subplots(figsize=(10, 0.55 * len(labels) + 2.2))
    for off, (p, s, col) in zip((0.2, -0.2), ((a, sa, COLORS[0]), (b, sb, COLORS[1]))):
        ax.barh([i + off for i in y], s.iloc[::-1].fillna(0), height=0.38, color=col,
                label=f"{p['name']} — {p['age']:.0f}y, {p['personality']}, £{p['wage_per_week']:,.0f}/wk")
    ax.set_yticks(list(y), labels); ax.set_xlim(0, 100)
    ax.set_xlabel(f"Percentile within {role} pool (100 = best; negative-weight stats inverted)")
    ax.set_title(f"{role}: {a['name']} ({fmt_pct(pa)} pct) vs {b['name']} ({fmt_pct(pb)} pct) — verdict: {call}", loc="left")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.06), ncol=1, frameon=False, fontsize=9)
    ax.grid(axis="x", color="#e5e5e5"); ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(sr.REPORTS / "compare.png", dpi=150)

    profile = pd.DataFrame({
        "": ["Club", "Age", "Position", "Personality", "Mins", "Wage £/wk", "Value", "Role pct"],
        a["name"]: [a["club"], a["age"], a["position"], a["personality"], a["mins"], a["wage_per_week"],
                    a["cost_fee"], pa],
        b["name"]: [b["club"], b["age"], b["position"], b["personality"], b["mins"], b["wage_per_week"],
                    b["cost_fee"], pb]})
    stats = pd.DataFrame({"stat (weight)": [f"{c} ({v:+d})" for c, v in w.items()],
                          a["name"]: sa.values.round(0), b["name"]: sb.values.round(0)})
    md = "\n".join([f"# {a['name']} vs {b['name']} — {role}", "", "![compare](compare.png)", "",
                    f"## Verdict: **{call}**", *[f"- {r}" for r in reasons], "",
                    "## Profile", sr.md_table(profile), "", "## Role stats (pool percentiles)", sr.md_table(stats)])
    (sr.REPORTS / "compare.md").write_text(md, encoding="utf-8")
    print(f"{role}: {a['name']} {fmt_pct(pa)} vs {b['name']} {fmt_pct(pb)}\nVERDICT: {call}")
    print("\n".join(f" - {r}" for r in reasons))
    print("Wrote reports/compare.png, reports/compare.md")


if __name__ == "__main__":
    main()

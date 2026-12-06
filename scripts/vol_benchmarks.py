"""Screen players against attacking Segundo Volante per-90 benchmarks.
Usage: python scripts/vol_benchmarks.py
Output: reports/vol_benchmarks.md
"""
import pandas as pd

import score_roles as sr

MIN_MINS = 1000
PEN_XG = 0.76  # xG FM assigns a penalty; used to strip penalties out of xG
# name: (column, low, high, elite). high=None means "low or more".
BENCH = {
    "Prog passes/90": ("pr_passes_per90", 7.0, None, 9.0),
    "OP key passes/90": ("op_kp_per90", 1.5, None, 2.2),
    "Pass %": ("pas_pct", 84, 89, None),
    "Shots/90": ("shot_per90", 1.8, None, 2.5),
    "NP-xG/90": ("npxg_per90", 0.15, None, 0.22),
    "Dribbles/90": ("drb_per90", 1.5, None, None),
    "Poss won/90": ("poss_won_per90", 6.0, None, None),
    "Interceptions/90": ("int_per90", 1.5, None, None),
    "Tackles att/90": ("tck_att_per90", 2.0, None, None),
}


def screen(df):
    d = df[df["mins"] >= MIN_MINS].copy()
    d["npxg_per90"] = (d["xg"] - PEN_XG * d["pens"].fillna(0)).clip(lower=0) / d["mins"] * 90
    d["tck_att_per90"] = d["tck_a"] / d["mins"] * 90  # export's tck_per90 is tackles WON
    met = pd.DataFrame({k: d[c].between(lo, hi) if hi else d[c] >= lo for k, (c, lo, hi, _) in BENCH.items()})
    elite = pd.DataFrame({k: d[c] >= e for k, (c, _, _, e) in BENCH.items() if e})
    d["met"], d["elite"] = met.sum(axis=1), elite.sum(axis=1)
    d["missed"] = met.apply(lambda r: ", ".join(k for k, ok in r.items() if not ok) or "—", axis=1)
    d["dm"] = d["pos_set"].map(lambda s: "DM" in s)
    return d.sort_values(["met", "elite", "npxg_per90"], ascending=False)


def _self_check():
    t = pd.DataFrame({"mins": [1800, 900], "xg": [4.0, 9.0], "pens": [0, 0], "tck_a": [50, 1],
                      "pos_set": [{"DM"}, {"MC"}], **{c: [99, 0] for c, *_ in BENCH.values()
                                                       if c not in ("npxg_per90", "tck_att_per90")}})
    t["pas_pct"] = [86, 95]
    r = screen(t)
    assert len(r) == 1 and r.iloc[0]["met"] == len(BENCH), r  # under-1000-min player dropped, all benchmarks met


def main():
    _self_check()
    d = screen(sr.load())
    cols = ["name", "age", "club", "source", "position", "mins", "met", "elite", *[c for c, *_ in BENCH.values()],
            "cost_fee", "wage_per_week", "missed"]
    fmt = lambda x: x[cols].assign(cost_fee=(x["cost_fee"] / 1e6).round(1),
                                   **{c: x[c].round(2) for c, *_ in BENCH.values()}).rename(
        columns={"cost_fee": "fee £M", "wage_per_week": "wage £/wk",
                 **{c: k for k, (c, *_) in BENCH.items()}})
    dm, mc = d[d["dm"]], d[~d["dm"] & d["pos_set"].map(lambda s: "MC" in s)]
    md = "\n".join([
        f"# Segundo Volante (Attack) benchmark screen",
        f"Players with ≥{MIN_MINS} mins, squad + scouting. {len(BENCH)} benchmarks; `met` = passed, `elite` = elite tier passed.",
        "Benchmarks: " + "; ".join(f"{k} {lo}{'–' + str(hi) if hi else '+'}" + (f" (elite {e}+)" if e else "")
                                   for k, (_, lo, hi, e) in BENCH.items()),
        f"NP-xG/90 is approximated as (xG − {PEN_XG} × penalties taken) / mins × 90. "
        "Touches in opposition box/90 is not in the export, so it isn't checked.", "",
        "## DM-capable (natural Volante position) — top 15", sr.md_table(fmt(dm.head(15))), "",
        "## M (C) only — would need DM retraining — top 5", sr.md_table(fmt(mc.head(5)))])
    (sr.REPORTS / "vol_benchmarks.md").write_text(md, encoding="utf-8")
    show = ["name", "age", "club", "source", "mins", "met", "elite", "missed"]
    print(f"DM-capable screened: {len(dm)}\n" + dm.head(15)[show].to_string(index=False))
    print("\nM (C)-only top 5:\n" + mc.head(5)[show].to_string(index=False))
    print("Wrote reports/vol_benchmarks.md")


if __name__ == "__main__":
    main()

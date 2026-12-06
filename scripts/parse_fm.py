"""Clean FM23 HTML exports -> CSV. Usage: python scripts/parse_fm.py"""
import re
from pathlib import Path

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

DATA = Path(__file__).resolve().parent.parent / "data"
NULLS = {"", "-", "N/A", "n/a", "NA", "nan", "None"}
TEXT_COLS = {"Name", "Position", "Inf", "Club", "Division", "Nat", "2nd Nat",
             "Home-Grown Status", "Personality", "Media Handling", "Preferred Foot"}
MULT = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}


def read_table(path):
    rows = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser").find_all("tr")
    header = [th.get_text(strip=True) for th in rows[0].find_all("th")]
    # FM exports some headers twice; the first copy is the per-90 / first-of-pair stat
    seen = {}
    for i, h in enumerate(header):
        seen[h] = seen.get(h, 0) + 1
        if seen[h] == 2:
            header[i] = h + "_2"
    if "Pres C_2" in header:  # first "Pres C" holds per-90 decimals, second holds totals
        header[header.index("Pres C")] = "Pres C/90"
        header[header.index("Pres C_2")] = "Pres C"
    body = [[td.get_text(" ", strip=True) for td in r.find_all("td")] for r in rows[1:]]
    return pd.DataFrame(body, columns=header)


def money(s):
    """'£1.5M' -> 1500000.0; anything unparseable -> NaN."""
    m = re.fullmatch(r"[£€$]?\s*(-?[\d,.]+)\s*([KMB]?)", s.strip(), re.I)
    return float(m[1].replace(",", "")) * MULT[m[2].upper()] if m else np.nan


def num(s):
    """Strip thousands commas, %, units (cm/kg/km) -> float."""
    s = re.sub(r"(,|%|\s*(cm|kg|km)$)", "", s.strip())
    try:
        return float(s)
    except ValueError:
        return np.nan


def snake(c):
    c = c.replace("%", " pct").replace("/90", " per90").replace("/", " per ").replace("-", " ")
    return re.sub(r"[^0-9a-z]+", "_", c.lower()).strip("_")


def clean(df):
    df = df.apply(lambda col: col.str.strip()).replace(r"^[-\s]+$", "", regex=True)
    df = df.mask(df.isin(NULLS))
    df = df.dropna(subset=["UID", "Name"], how="all").reset_index(drop=True)
    out = {}

    for c in df.columns:
        v = df[c]
        if c in TEXT_COLS:
            out[c] = v
        elif c == "Wage":
            # FM can display wages per week, month or year; normalise everything to per week.
            per = v.fillna("").str.extract(r"p/([wma])", expand=False).map({"w": 1, "m": 12 / 52, "a": 1 / 52})
            out["Wage per week"] = v.fillna("").str.replace(r"p/[wma]", "", regex=True).map(money) * per.fillna(1)
        elif c in ("Transfer Value", "Asking Price"):
            parts = v.fillna("").str.split(r"\s+-\s+", n=1, expand=True).reindex(columns=[0, 1])
            lo, hi = parts[0].map(money), parts[1].fillna(parts[0]).map(money)
            out[c + " Min"], out[c + " Max"] = lo, hi
            out[c + " Mid"] = (lo + hi) / 2
            if c == "Transfer Value":
                out["Not For Sale"] = v.eq("Not for Sale")
        elif c == "Apps":
            # FM shows "37 (5)" = 37 starts + 5 sub appearances
            ap = v.fillna("").str.extract(r"^(\d+)(?:\s*\((\d+)\))?$").astype(float)
            out["Apps Start"], out["Apps Sub"] = ap[0], ap[1].fillna(0).where(ap[0].notna())
            out["Apps"] = out["Apps Start"] + out["Apps Sub"]
        else:
            out[c] = v.fillna("").map(num)

    out = pd.DataFrame(out)
    if "Av Rat_2" in out and out["Av Rat"].equals(out["Av Rat_2"]):
        out = out.drop(columns="Av Rat_2")
    out["UID"] = out["UID"].astype("Int64")
    out.columns = [snake(c) for c in out.columns]
    assert out.columns.is_unique, out.columns[out.columns.duplicated()].tolist()
    return out


def _self_check():
    assert money("£95,000") == 95000 and money("£1.5M") == 1.5e6 and money("£800K") == 8e5
    assert np.isnan(money("Not for Sale"))
    assert num("1,234") == 1234 and num("42%") == 42 and num("10.5km") == 10.5 and num("188 cm") == 188
    assert snake("xG/90") == "xg_per90" and snake("Shot %") == "shot_pct"
    w = clean(pd.DataFrame({"UID": ["1", "2", "3"], "Name": ["a", "b", "c"],
                            "Wage": ["£5,200 p/w", "£52,000 p/a", "£12,000 p/m"]}))["wage_per_week"]
    assert w.round(2).tolist() == [5200, 1000, round(12000 * 12 / 52, 2)], w.tolist()


if __name__ == "__main__":
    _self_check()
    for src, dst in [("squad.html", "squad_clean.csv"), ("scouting_pool.html", "scouting_clean.csv")]:
        df = clean(read_table(DATA / src))
        df.to_csv(DATA / dst, index=False)
        print(f"\n=== {dst}: {len(df)} players, {df.shape[1]} columns ===")
        print(list(df.columns))

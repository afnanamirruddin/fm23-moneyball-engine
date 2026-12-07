# FM23 Director of Football Toolkit

[![tests](https://github.com/afnanamirruddin/fm23-moneyball-engine/actions/workflows/tests.yml/badge.svg)](https://github.com/afnanamirruddin/fm23-moneyball-engine/actions/workflows/tests.yml)

A data-driven recruitment and squad-planning toolkit for **Football Manager 2023**. It turns FM's HTML exports into clean datasets. Players are scored against the roles of a specific tactic, and the toolkit produces squad audits, scouting dossiers and head-to-head comparisons. Every number comes from a reproducible Python script.

Built for a Manchester United save running a **3-4-2-1** with a high press, short build-up and runners into the box. Role weights and rules are in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

---

## Overview

| Question | Script | Output |
|---|---|---|
| How well does each player fit each role in my tactic? | `score_roles.py` | `reports/role_scores.csv` |
| Who are the best-value young targets? | `score_roles.py` | `reports/recruitment_targets.csv`, `reports/top_targets_mes.png` |
| Who should I sell or loan out, and where is my XI weakest? | `audit_squad.py` | `reports/squad_audit.md`, `reports/squad_matrix.png` |
| Who are the top 10 targets for one role? | `scout.py` | `reports/scout_<ROLE>.md` |
| Is this target better than my current starter? | `compare.py` | `reports/compare.md`, `reports/compare.png` |

**How a player is evaluated:**
- **Role score:** the player is pooled with every squad and scouted player who has at least 450 minutes and can play the role. Each weighted per-90 stat is z-scored inside that pool, combined with the role's weights, and turned into a **role percentile** (0–100).
- **Moneyball Efficiency Score (MES):** role percentile ÷ (transfer fee + annual wage), in £M. It ranks targets by output per pound.
- **Rules:** the club's budget, age and selling rules are applied automatically. See [Methodology](docs/METHODOLOGY.md).

---

## Project structure

```
data/
  squad.html, scouting_pool.html      # raw FM exports (not committed)
  squad_clean.csv, scouting_clean.csv # cleaned datasets
formation/                            # tactic screenshots + .fmf tactic file
scripts/
  parse_fm.py      # HTML -> clean CSV
  score_roles.py   # role scores, recruitment targets, sell flags (shared config lives here)
  audit_squad.py   # squad audit + matrix chart
  scout.py         # per-role scouting dossier
  compare.py       # target vs starter head-to-head
reports/                              # every generated output
docs/METHODOLOGY.md                   # tactic, role weights, scoring and decision rules
```

---

## Setup

Requires Python 3.10+.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

---

## FM23 export setup

The parser reads FM's **Print Screen → Web Page** export, so you need two exports: one of the squad and one of the scouting pool.

1. **Create a custom view.** Use the same view on both the *Squad* screen and the *Scouting → Players* (or Player Search) screen.
   - Use *Views → Custom → Edit View* and add the columns listed below.
   - Save the view and apply it on both screens.
2. **Export the squad.**
   - Open *Squad*, select all players, then press **Ctrl + P** → *Web Page*.
   - Save it as `data/squad.html`.
3. **Export the scouting pool.**
   - Open your shortlist or player search results.
   - Press **Ctrl + P** → *Web Page* and save it as `data/scouting_pool.html`.
4. **Use the same season.** Take both exports from the same point in the season, so minutes and per-90 values are comparable.

**Required columns.** The parser expects these headers exactly as FM names them:

- **Identity:** UID, Name, Position, Age, Height, Weight, Inf, Club, Division, Nat, 2nd Nat, Home-Grown Status, Personality, Media Handling, Preferred Foot
- **Money:** Wage, Transfer Value, Asking Price
- **Volume:** Mins, Apps, Starts, Gls, Ast, xG, xA, Av Rat
- **Per-90 and rate stats used by the role weights:** xG/90, xA/90, Gls/90, Asts/90, Shot/90, ShT/90, Conv %, xG/shot %, Ch C/90, OP-KP/90, Drb/90, Pr passes/90, Ps C/90, Pas %, Pres C (per-90 column), Poss Won/90, Poss Lost/90, Tck/90, Tck R, Int/90, Hdrs W/90, Hdr %, Clr/90, Blk/90, Cr C/90, Cr C/A, Sprints/90, Dist/90, xGP/90, Sv %, Con/90

The parser also keeps any other columns in the view, such as K Tck/90 or Clean sheets. `score_roles.py` stops with a clear error if a column used by the weights is missing.

**What the cleaning handles:**
- `-`, `N/A` and blanks become empty values.
- `£` and `€` amounts with `K`/`M`/`B` become plain numbers. A value range like `£47M - £69M` becomes `_min`, `_max` and `_mid` columns.
- `Not for Sale` becomes a flag.
- `p/w` is removed from wages.
- `%`, `cm`, `kg` and `km` are stripped and the values become numbers.
- Thousands separators are removed (`1,350` becomes 1350).
- `Apps` like `37 (5)` is split into starts, sub appearances and total.
- FM's duplicate headers are de-duplicated.
- Column names become snake_case: `xG/90` becomes `xg_per90`, `Pas %` becomes `pas_pct`.

---

## Scripts reference

Run every script from the repository root.

### `parse_fm.py`
```powershell
python scripts/parse_fm.py
```
Cleans `data/squad.html` and `data/scouting_pool.html` into `data/squad_clean.csv` and `data/scouting_clean.csv`. It prints the cleaned column names and the player count for each file.

### `score_roles.py`
```powershell
python scripts/score_roles.py
```
Scores every eligible player (at least 450 minutes) in each tactical role. It writes:
- `reports/role_scores.csv`: one row per player per role, with score, percentile and pool size.
- `reports/recruitment_targets.csv`: scouts aged 18–24 at the 60th percentile or above, top 10 per role by MES.
- `reports/sell_flags.csv`: each squad player's best role and the selling-rule flags.
- `reports/top_targets_mes.png`: the 15 most efficient targets.

The role weights, eligibility, thresholds and budgets are all defined at the top of this file.

### `audit_squad.py`
```powershell
python scripts/audit_squad.py
```
Re-runs `score_roles.py` and picks the best XI from players at the club: the combination with the highest total role percentile, where each player fills at most one slot. It then writes:
- `reports/squad_audit.md`: headline numbers, best XI, the 3 weakest XI positions, the Sell, Loan Out and watch lists, a transfer-window buy plan, and the window balance (fees, sale income, net spend, wages).
  - The best XI uses side rules: wide CBs by foot, wing-backs by flank.
- `reports/squad_matrix.png`: age against best role percentile, with bubble size showing weekly wage.

### `scout.py`
```powershell
python scripts/scout.py VOL-At
```
Writes `reports/scout_<ROLE>.md`, a top-10 dossier for the role. For each target it gives a profile, output, cost, MES, budget fit, and the 3 strongest and 2 weakest weighted stats as percentiles within the role pool.

Valid roles: `SK-Su`, `BPD-Co`, `WCB-Su`, `DM-De`, `VOL-At`, `CWB-At`, `SS-At`, `AF-At`.

### `vol_benchmarks.py`
```powershell
python scripts/vol_benchmarks.py
```
Screens every player with 1,000+ minutes against per-90 benchmarks for an attacking Segundo Volante. Writes `reports/vol_benchmarks.md`.

- **Benchmarks (9):** progressive passes, open-play key passes, pass %, shots, non-penalty xG, dribbles, possession won, interceptions and tackles attempted.
- **Output:** players are split into DM-capable and M (C)-only (who would need DM retraining). Each player shows how many benchmarks they meet and which ones they miss.

### `compare.py`
```powershell
python scripts/compare.py "João Gomes vs Jordan Henderson"
python scripts/compare.py "Luka Sučić vs Scott McTominay" --role VOL-At
```
Compares a target with a current starter on every weighted stat for one role. If you don't pass `--role`, the script uses the role both players can play where the target scores highest. It also compares age, personality and wage.

Writes `reports/compare.png` and `reports/compare.md`, and returns a verdict:

| Verdict | Condition |
|---|---|
| **SIGN** | The target is at the 60th percentile or above in the role, beats the starter by at least 5 points, is affordable and is 30 or younger. |
| **BACKUP ONLY** | The target is at the 60th percentile or above and affordable, but isn't a clear upgrade (or is over 30). |
| **PASS** | The target is below the 60th percentile, unaffordable, unpriced, or has too few minutes. |

Name matching ignores accents and case. If a name matches more than one player, the script lists the matches and stops.

---

## Workflow

A typical transfer window:

1. **Export:** save fresh `squad.html` and `scouting_pool.html` from FM23.
2. **Clean:** `python scripts/parse_fm.py`
3. **Audit:** `python scripts/audit_squad.py`. Read `reports/squad_audit.md` for who to sell or loan and the 3 weakest XI positions.
4. **Scout:** run `python scripts/scout.py <ROLE>` for each weak position, and read the dossiers.
5. **Compare:** run `python scripts/compare.py "<Target> vs <Starter>"` for each serious candidate.
6. **Decide:** act on the SIGN, BACKUP ONLY and PASS verdicts, keeping to the £300M fee budget and £6M/week wage budget.
7. **Repeat** after each window or mid-season, with new exports.

---

## Known limitations

- **No contract data.** The current exports have no contract-expiry column, so these rules are skipped and reported as such:
  - the "contract expiring in under 12 months" recruitment priority
  - the "under 18 months left" selling trigger
- **Small goalkeeper pool.** About 20 keepers pass the minutes threshold, so SK-Su percentiles are noisy.
- **Output only, not attributes.** Percentiles are relative to the exported pool. The toolkit measures what players produce, not their FM attributes or potential.

---

© Afnan Amirruddin. All rights reserved. Shared for viewing and learning.

# Methodology

## Tactic: 3-4-2-1 (Balanced, Structured)

| Line | Roles |
|---|---|
| GK | Sweeper Keeper (Support) |
| Back three | Wide CB (Support), Ball-Playing Defender (Cover), Wide CB (Support) |
| Midfield | Complete Wing-Back (Attack) ×2, Defensive Midfielder (Defend), Volante (Attack) |
| Front three | Shadow Striker (Attack) ×2, Advanced Forward (Attack) |

**Team instructions:**
- **In possession:** shorter passing, play out of defence, pass into space, work ball into box, mixed crosses, higher tempo, narrow, be more expressive.
- **Transition:** counter-press, counter; the goalkeeper distributes quickly and rolls it out.
- **Out of possession:** high press, higher defensive line, step up more, trigger press much more often, prevent short GK distribution, get stuck in, trap outside.

The role weights reward what this tactic needs:
- ball progression and press resistance from the back
- pressing volume from every outfield line
- penalty-box presence from the Volante and both Shadow Strikers
- width from the wing-backs, because the front three play narrow

Screenshots of every tactic screen are in [`formation/`](../formation).

## Role weights

Each role's weights add up to 100 in absolute value. A **negative** weight means lower is better.

| Role | Eligible positions | Weighted stats |
|---|---|---|
| SK-Su | GK | xgp_per90 30, pas_pct 20, sv_pct 15, ps_c_per90 15, pr_passes_per90 10, con_per90 −10 |
| BPD-Co | D (C) | pr_passes_per90 20, pas_pct 15, int_per90 15, hdrs_w_per90 10, hdr_pct 10, tck_r 10, clr_per90 5, blk_per90 5, poss_lost_per90 −10 |
| WCB-Su | D (C) | tck_per90 15, int_per90 15, pr_passes_per90 15, tck_r 10, hdrs_w_per90 10, drb_per90 10, pres_c_per90 10, pas_pct 10, cr_c_per90 5 |
| DM-De | DM | int_per90 20, tck_per90 15, poss_won_per90 15, pas_pct 15, tck_r 10, pres_c_per90 10, hdrs_w_per90 5, poss_lost_per90 −10 |
| VOL-At | DM (the Volante plays from the DM strata) | xg_per90 20, pres_c_per90 15, shot_per90 10, op_kp_per90 10, pr_passes_per90 10, poss_won_per90 10, xa_per90 10, dist_per90 10, drb_per90 5 |
| CWB-At | WB/D/M (L or R) | xa_per90 20, cr_c_per90 15, drb_per90 15, pr_passes_per90 10, ch_c_per90 10, sprints_per90 10, pres_c_per90 10, cr_c_per_a 5, tck_per90 5 |
| SS-At | AM (L/C/R), ST (C) | xg_per90 25, pres_c_per90 15, gls_per90 10, sht_per90 10, xg_per_shot_pct 10, xa_per90 10, ch_c_per90 10, drb_per90 10 |
| AF-At | ST (C) | xg_per90 25, gls_per90 15, conv_pct 10, sht_per90 10, xg_per_shot_pct 10, sprints_per90 10, pres_c_per90 10, drb_per90 10 |

The weights are defined in `scripts/score_roles.py` (`ROLES`). That file is the source of truth, so keep this table in sync with it.

**Side rules for the XI:**
- **Wide centre-backs go by foot.** The left WCB needs a strong left foot (Left, Left Only or Either), and the right WCB a strong right foot (Right, Right Only or Either).
- **Wing-backs go by position.** Each CWB must be listed for their flank as a WB, D or M.

## Scoring

1. **Pool:** squad and scouted players with **at least 450 minutes** whose FM position matches the role. Players below 450 minutes are never scored.
2. **Z-scores:** each weighted stat is standardised within the pool. A missing value is treated as the pool mean (z = 0).
3. **Role score** = Σ(weight × z) / 100.
4. **Role percentile** = the player's rank by role score within the pool, from 0 to 100.

## Recruitment

- **Eligibility:**
  - scouted players aged **18–24**
  - **role percentile of 60 or more**
  - priced: transfer value, or asking price if the player is Not for Sale
- **Moneyball Efficiency Score (MES)** = role percentile ÷ (fee mid-point + weekly wage × 52), with cost in £M.
- **Shortlist:** the top 10 per role by MES. Each target is checked against the **£300M** transfer budget and the remaining room in the **£6M/week** wage budget.

## Transfer-window buy plan (`audit_squad.py`)

`audit_squad.py` makes at most one signing per XI slot, starting with the weakest slot. For each slot it picks the target with the best MES that:
- passes the recruitment filters (age 18–24, 60th percentile or above, priced)
- beats the current starter by at least 5 points
- fits the slot's side rule
- fits the remaining fee and wage budget

The report also shows:
- sale income, using the mid-point transfer value of every player on the Sell list
- the wages freed by those sales
- the net spend

## Selling and loans (squad only, using each player's best role)

| Recommendation | Trigger |
|---|---|
| Sell | Age 28 or over **and** best role percentile below 35 |
| Sell | Best role percentile below 40 (poor tactical fit), age 24 or over |
| Loan Out | Age 23 or under with best role percentile below 40, or aged 18–23 with fewer than 450 minutes |
| Watch | Squad wage percentile at least 25 points above best role percentile (overpaid; the contract-length half of this rule is pending) |

## Head-to-head verdicts (`compare.py`)

| Verdict | Rule |
|---|---|
| SIGN | Target at the 60th percentile or above, at least 5 points above the starter, affordable, and 30 or younger |
| BACKUP ONLY | Target at the 60th percentile or above and affordable, but not a clear upgrade (or over 30) |
| PASS | Below the 60th percentile, unaffordable or unpriced, or too few minutes |

A target with a risky personality (for example Unambitious, Temperamental or Casual) gets a warning but no automatic downgrade.

## Pending: contract rules

Two rules need a contract-expiry column, which the current FM view doesn't export:
- the recruitment priority for players whose contract expires in under 12 months
- the selling trigger for overpaid players with under 18 months left

Until that column is added, every report says these rules were skipped.

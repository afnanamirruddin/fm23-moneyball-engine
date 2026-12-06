# Squad Audit — Manchester United (07 Dec 2026)

![Squad matrix](squad_matrix.png)

## Headline
- Players registered: **86** · scored (≥450 mins): **30** · at club: **77**
- Weekly wages: **£1,881,525** of £6,000,000 budget (**£4,118,475** headroom)
- Recommended: **2 Sell**, **22 Loan Out**

## Best XI (current tactic, at-club players only)
| slot | player | age | foot | role_pct |
| --- | --- | --- | --- | --- |
| SK-Su | Dennis Seimen | 19 | Left | 100 |
| WCB-Su (L) | Álvaro Fernández | 21 | Left | 97.3 |
| BPD-Co | Piero Hincapié | 23 | Left | 93.2 |
| WCB-Su (R) | João Fonseca | 18 | Right | 78.4 |
| CWB-At (L) | Fran García | 25 | Left | 100 |
| DM-De | Jordan Henderson | 34 | Right | 61.2 |
| VOL-At | Scott McTominay | 28 | Right | 100 |
| CWB-At (R) | Amad Diallo | 22 | Left | 97.2 |
| SS-At (L) | Isak Hansen-Aarøen | 20 | Right | 78.9 |
| SS-At (R) | Dominik Szoboszlai | 24 | Right | 85.9 |
| AF-At | Benjamin Šeško | 21 | Right | 95.8 |

## Top 3 weakest XI positions — recruitment priorities
1. **DM-De** — Jordan Henderson (61.2 pct)
2. **WCB-Su (R)** — João Fonseca (78.4 pct)
3. **SS-At (L)** — Isak Hansen-Aarøen (78.9 pct)

Run `python scripts/scout.py <ROLE>` for each to build a shortlist.

## Sell
Triggers: age ≥28 and best role < 35th pct, or best role < 40th pct at age ≥24.
| name | age | club | best_role | best_role_pct | wage_per_week | flag_aging_low_output | flag_poor_fit |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Teun Koopmeiners | 26 | Man Utd | DM-De | 38.8 | 50,000 | False | True |
| Matthijs de Ligt | 25 | Man Utd | BPD-Co | 39.2 | 125,000 | False | True |

## Loan Out
Prospects (≤23) below the 40th percentile in their best role:
| name | age | club | best_role | best_role_pct | mins |
| --- | --- | --- | --- | --- | --- |
| Leny Yoro | 19 | APOEL | BPD-Co | 4.1 | 720 |
| João Neves | 20 | Montpellier | VOL-At | 17.5 | 1,179 |
| Nico Paz | 20 | Man Utd | SS-At | 27.5 | 456 |

Prospects (18–23) at the club with < 450 league minutes — need game time:
| name | age | position | mins |
| --- | --- | --- | --- |
| Elyh Harrison | 18 | GK |  |
| Dean Huijsen | 19 | D (C) | 188 |
| Zach Abbott | 18 | D (C) |  |
| James Lloyd | 18 | D (C) |  |
| Jorrel Hato | 18 | D (LC) | 360 |
| Jayden Meghoma | 18 | D (LC) |  |
| Wisdom Amey | 19 | D (RLC), WB (R) | 90 |
| Nico O'Reilly | 19 | D (L), WB (RL), AM (C), ST (C) | 154 |
| James Nolan | 19 | D/WB (RL) |  |
| Mark Conway | 18 | WB/M/AM (R) |  |
| Andrey Santos | 20 | DM, M (C) | 150 |
| Aleksandar Pavlovic | 20 | DM, M (C) | 449 |
| Finley McAllister | 18 | DM, M (C) | 27 |
| Jobe Bellingham | 19 | DM, M/AM (C) | 51 |
| Daniel Rigge | 18 | M/AM (C) |  |
| Alphadjo Cissè | 19 | M/AM (C) | 156 |
| Jordan Williams | 18 | M/AM (C) |  |
| Zak Lovelace | 18 | ST (C) |  |
| George Ilenikhena | 18 | ST (C) |  |

## Watch list — overpaid vs output (contract length unknown)
| name | age | best_role | best_role_pct | wage_per_week | wage_pct_squad |
| --- | --- | --- | --- | --- | --- |
| Teun Koopmeiners | 26 | DM-De | 38.8 | 50,000 | 70 |
| Matthijs de Ligt | 25 | BPD-Co | 39.2 | 125,000 | 93.3 |

## Transfer window — Buy plan
One signing per XI slot (weakest first): best Moneyball Efficiency Score among scouts aged 18–24 at ≥60th pct
who beat the current starter by ≥5 points, within the remaining fee and wage budget. WCB side = matching strong foot.
| slot | replaces | target | club | age | foot | role_pct | gain | fee £M | wage £/wk | mes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DM-De | Jordan Henderson (61) | João Gomes | Real Madrid | 23 | Right Only | 82.5 | 21.3 | 24.5 | 92,000 | 2.8 |
| WCB-Su (R) | João Fonseca (78) | Jurriën Timber | Ajax | 23 | Right | 91.9 | 13.5 | 84 | 76,000 | 1.0 |
| SS-At (L) | Isak Hansen-Aarøen (79) | Giacomo Raspadori | Napoli | 24 | Either | 84.5 | 5.6 | 74.5 | 110,000 | 1.1 |

## Window balance
| | Amount |
| --- | --- |
| Fees spent | £183.0M of £300M |
| Wages added | £278,000/wk of £4,118,475/wk headroom |
| Sale income (Sell list, value mid-point) | £140.0M |
| Wages freed by sales | £175,000/wk |
| **Net spend** | **£43.0M** |

> Skipped: contract-expiry rules (no `Expires` column in the export).

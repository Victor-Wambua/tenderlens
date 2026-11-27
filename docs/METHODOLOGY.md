# Methodology

Version **1.0.0** (`src/tenderlens/indicators/thresholds.json`). Reference date: `TL_REFERENCE_DATE` or today. Every run stores the configuration, a hash of the configuration, a fingerprint of the input data, a hash of the results, and each result's calculation inputs. `tenderlens indicators --verify` (and `verify_run`) recomputes the current run from the stored configuration and compares hashes.

## Rules for every indicator
- **Visibility:** results are shown only to verified roles (analyst, moderator, admin) unless `TL_PUBLIC_INDICATORS=true`. The methodology (rules, thresholds, limits) is always public.
- Indicators are **for further investigation - not allegations.** No numeric risk score, no ranking, no "most risky" list.
- Each result shows: rule id and name, explanation with the numbers, confidence (Low/Medium/High), computed date, supporting record links, stored inputs, limits ("what this does not mean"), and a link to this methodology.
- Indicators use only published fields. A field that is absent is never assumed; where a rule needs a field that is absent the indicator is **not computed** (stated per indicator).
- Money is integer minor units; only KES records enter value indicators.

## The eight indicators
| Id | Subject | Rule | Default threshold | Confidence | Not computed when |
|---|---|---|---|---|---|
| I1 Missing publication information | contract | A contract lacks contract value, number of tenderers or award date | any of the 3 missing | High | no contract record exists |
| I2 Repeated awards to one supplier | supplier (per entity) | Same entity, trailing 365 days to the reference date: supplier has >= 3 awards AND >= 40% of the entity's KES award value | 3 awards, 40% | High if supplier awards >= 5; Medium if 3-4; Low if the entity's field completeness < 75% | awards lack value/date |
| I3 Large contract variation | contract | (sum of variation value changes) / original value > 15% (net of decreases) | 15% | High if every variation carries a publisher rationale; else Medium | no original value |
| I4 Unusual pricing | contract | Original value > 2.0x or < 0.4x the median of the *other* contracts with the same category and sector | 8 comparables min | Medium; Low if comparables span > 10x (max/min) | < 8 comparables |
| I5 Limited competition | contract | Published tenderers <= 2 and method contains "open" | 2 | Medium | tenderers unpublished or method not open |
| I6 Repeated time extensions | contract | >= 2 end-date extensions recorded | 2 | High | no history |
| I7 Incomplete entity reporting | entity | Field completeness of the entity's tender records < 75% | 75%, >= 5 tenders | Medium | fewer than 5 tenders |
| I8 Missing completion documentation | contract | Current end date passed by more than 30 days and no completion record | 30 days | Medium | no end date |

Boundaries are strict as written (I3 `>`, I4 `>`/`<`, I8 `>`; I2 uses `>=` for both thresholds). They are covered by hand-computed golden tests (`tests/test_indicators_golden.py`).

### Worked example (I3, synthetic contract 7)
Original value KES 170,000,000. Variations recorded in two later releases: +13,940,000 (8.2%) and +17,000,000 (10.0%). Sum 30,940,000 / 170,000,000 = 18.2% > 15% so I3 fires; both amendments carry a publisher rationale so confidence is High. Its two end-date changes (+60 and +45 days) trigger I6 (105 days); the final end date 2026-07-05 passed 145 days before 2026-11-27 with no completion record, so I8 fires.

## Derived facts
- **Current contract value** = original value + sum of recorded variation changes.
- **Completion documented** = a `completionCertificate` contract document or a completion milestone with status `met`. A contract status of "closed" alone is not treated as completion evidence.
- **Variation / extension** = change in contract value / end date between successive published releases (D6 in DECISIONS.md).
- **Field completeness** (entity, county, overall) = populated applicable fields / applicable fields, per tender: method, publication date, closing date, estimate value, plus an award for tenders with status "complete". It measures record completeness, not the share of national procurement captured.

## Analytics (`analytics.py`, version 1.0.0)
Every analytics output contains a `coverage` block (tenders and awards in scope, % with estimate, % complete tenders with an award, % awards with value/contract/supplier, entities reporting and below 75% completeness, datasets with data class and licence, quality-issue counts, and a plain-language statement). The UI renders the statement above every figure and calls values **recorded**, never total. Financial year = 1 July to 30 June, filtered on award date (values) and publication date (tender counts). County tiles are hatched when completeness < 60%. Snapshots (`analytics_snapshots`) store inputs, output and an output hash; tests recompute and match, and detect data change.

## Limits of this methodology
Comparables for I4 are coarse (category and sector only). I2 cannot distinguish legitimate framework awards. Thresholds are defaults chosen for transparency, not calibrated against outcomes; they are config values meant to be reviewed with domain experts and legal counsel before any public launch.

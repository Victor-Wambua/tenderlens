"""Golden tests: every expectation below is computed BY HAND from the tiny fixtures in this file, not by running the engine."""
from __future__ import annotations

from datetime import date

import pytest

from tenderlens import models as m
from tenderlens.db import SessionLocal
from tenderlens.indicators.engine import (AmendmentRow, AwardRow, ContractRow, Snapshot, TenderRow, compute, config_hash, entity_completeness,
                                          fingerprint, load_config, result_hash, run_indicators, verify_run)

REF = date(2026, 11, 27)
CFG = load_config()
KES = 100  # minor units per KES


def tender(i, entity=1, cat="works", sector="Roads", method="Open tender", status="complete", pub="2026-01-01", closing="2026-01-22", est=1000 * KES, n=5):
    return TenderRow(i, f"oc-{i}", entity, cat, sector, method, status, pub, closing, est, n)


def award(i, tid, sup=1, val=1000 * KES, dt="2026-06-01"):
    return AwardRow(i, tid, sup, val, "KES", dt)


def contract(i, aid, tid, val=1000 * KES, end="2027-01-01", done=False):
    return ContractRow(i, aid, tid, val, "KES", end, done)


def only(res, ind):
    return [r for r in res if r.indicator == ind]


# ---------------------------------------------------------------- I1
def test_i1_lists_each_missing_field_and_ignores_complete_records():
    s = Snapshot(tenders=[tender(1, n=None), tender(2), tender(3)], awards=[award(1, 1), award(2, 2, dt=None), award(3, 3)],
                 contracts=[contract(1, 1, 1), contract(2, 2, 2), contract(3, 3, 3, val=None)])
    s.awards[2].value_minor = None
    r = {x.subject_id: x for x in only(compute(s, REF, CFG), "I1")}
    assert set(r) == {1, 2, 3}
    assert r[1].inputs["missing"] == ["number of tenderers"]
    assert r[2].inputs["missing"] == ["award date"]
    assert r[3].inputs["missing"] == ["contract value"] and r[3].confidence == "High"
    ok = Snapshot(tenders=[tender(1)], awards=[award(1, 1)], contracts=[contract(1, 1, 1)])
    assert only(compute(ok, REF, CFG), "I1") == []


# ---------------------------------------------------------------- I2
def i2_snapshot(n_awards, share_num, others_val, dt="2026-06-01", completeness_ok=True):
    """Supplier 1 wins n_awards of 100 KES each from entity 1; other suppliers have total others_val KES."""
    t = [tender(i) for i in range(1, n_awards + 2)]
    if not completeness_ok:
        for x in t:
            x.method = ""
            x.closing_date = None
            x.estimate_minor = None
    a = [award(i, i, sup=1, val=100 * KES, dt=dt) for i in range(1, n_awards + 1)]
    a.append(award(n_awards + 1, n_awards + 1, sup=2, val=others_val * KES, dt=dt))
    return Snapshot(tenders=t, awards=a)


def test_i2_fires_at_three_awards_and_forty_percent():
    # 3 awards x 100 = 300 ; others 450 -> share 300/750 = 0.40 exactly -> fires (>=)
    r = only(compute(i2_snapshot(3, 0.4, 450), REF, CFG), "I2")
    assert len(r) == 1 and r[0].subject_id == 1 and r[0].inputs["share"] == 0.4 and r[0].confidence == "Medium"


def test_i2_does_not_fire_below_thresholds():
    assert only(compute(i2_snapshot(3, 0, 451), REF, CFG), "I2") == []   # 300/751 = 0.3995
    assert only(compute(i2_snapshot(2, 0, 10), REF, CFG), "I2") == []    # only 2 awards


def test_i2_window_excludes_old_awards():
    assert only(compute(i2_snapshot(3, 0, 10, dt="2025-11-26"), REF, CFG), "I2") == []   # 366 days before ref
    assert len(only(compute(i2_snapshot(3, 0, 10, dt="2025-11-27"), REF, CFG), "I2")) == 1  # exactly 365 days


def test_i2_confidence_levels():
    assert only(compute(i2_snapshot(5, 0, 10), REF, CFG), "I2")[0].confidence == "High"
    assert only(compute(i2_snapshot(3, 0, 10, completeness_ok=False), REF, CFG), "I2")[0].confidence == "Low"


# ---------------------------------------------------------------- I3
def i3_snapshot(changes, original=1000 * KES, rationale="r"):
    s = Snapshot(tenders=[tender(1)], awards=[award(1, 1)], contracts=[contract(1, 1, 1, val=original)])
    s.amendments = [AmendmentRow(1, "variation", c, None, rationale) for c in changes]
    return s


def test_i3_boundary_is_strictly_greater_than_fifteen_percent():
    assert only(compute(i3_snapshot([150 * KES]), REF, CFG), "I3") == []                       # exactly 15.0%
    r = only(compute(i3_snapshot([151 * KES]), REF, CFG), "I3")                                # 15.1%
    assert len(r) == 1 and r[0].inputs["pct"] == 0.151 and r[0].confidence == "High"


def test_i3_cumulative_and_net_of_decreases_and_confidence():
    r = only(compute(i3_snapshot([80 * KES, 90 * KES]), REF, CFG), "I3")      # 170/1000 = 17%
    assert r[0].inputs["variation_total_minor"] == 170 * KES and r[0].inputs["n"] == 2
    assert only(compute(i3_snapshot([200 * KES, -60 * KES]), REF, CFG), "I3") == []   # net 14%
    assert only(compute(i3_snapshot([200 * KES], rationale=""), REF, CFG), "I3")[0].confidence == "Medium"


# ---------------------------------------------------------------- I4
def i4_snapshot(subject_val, others):
    t = [tender(i, cat="services", sector="ICT") for i in range(1, len(others) + 2)]
    a = [award(i, i) for i in range(1, len(others) + 2)]
    vals = [subject_val] + list(others)
    c = [contract(i, i, i, val=v * KES) for i, v in zip(range(1, len(vals) + 1), vals, strict=True)]
    return Snapshot(tenders=t, awards=a, contracts=c)


def test_i4_needs_eight_comparables_and_strict_two_times_median():
    others = [100, 100, 100, 100, 100, 100, 100, 100]               # median 100
    assert only(compute(i4_snapshot(201, others[:7]), REF, CFG), "I4") == []                     # 7 comparables
    r = [x for x in only(compute(i4_snapshot(201, others), REF, CFG), "I4") if x.subject_id == 1]
    assert len(r) == 1 and r[0].inputs["ratio"] == 2.01 and r[0].inputs["median_minor"] == 100 * KES and r[0].confidence == "Medium"
    assert [x for x in only(compute(i4_snapshot(200, others), REF, CFG), "I4") if x.subject_id == 1] == []   # exactly 2.0x
    assert [x for x in only(compute(i4_snapshot(40, others), REF, CFG), "I4") if x.subject_id == 1] == []    # exactly 0.4x
    assert len([x for x in only(compute(i4_snapshot(39, others), REF, CFG), "I4") if x.subject_id == 1]) == 1


def test_i4_low_confidence_when_comparables_are_dispersed():
    others = [10, 20, 50, 100, 100, 100, 150, 120]                  # median 100, max/min 12 > 10
    r = [x for x in only(compute(i4_snapshot(500, others), REF, CFG), "I4") if x.subject_id == 1]
    assert r and r[0].inputs["median_minor"] == 100 * KES and r[0].confidence == "Low"


# ---------------------------------------------------------------- I5
def test_i5_open_tenders_with_two_or_fewer_tenderers_only():
    t = [tender(1, n=2), tender(2, n=3), tender(3, n=1, method="Restricted tender"), tender(4, n=None), tender(5, n=0)]
    a = [award(i, i) for i in range(1, 6)]
    c = [contract(i, i, i) for i in range(1, 6)]
    ids = sorted(x.subject_id for x in only(compute(Snapshot(t, a, c), REF, CFG), "I5"))
    assert ids == [1, 5]


# ---------------------------------------------------------------- I6
def test_i6_two_extensions_required():
    s = Snapshot(tenders=[tender(1), tender(2)], awards=[award(1, 1), award(2, 2)], contracts=[contract(1, 1, 1), contract(2, 2, 2)])
    s.amendments = [AmendmentRow(1, "extension", None, 30, ""), AmendmentRow(2, "extension", None, 30, ""), AmendmentRow(2, "extension", None, 15, ""),
                    AmendmentRow(2, "variation", 5, None, "")]
    r = only(compute(s, REF, CFG), "I6")
    assert [x.subject_id for x in r] == [2] and r[0].inputs == {"n": 2, "days": 45, "threshold": 2}


# ---------------------------------------------------------------- I7
def test_i7_completeness_arithmetic_and_threshold():
    # entity 1: 5 tenders complete w/ award; each 5 applicable fields. 4 pass fully (20), 1 loses 2 fields -> 23/25 = 92%
    # entity 2: 5 tenders, each loses estimate & closing -> 3/5 each = 15/25 = 60%
    # entity 3: only 4 tenders with 0%: below min_tenders so not computed
    t, a, tid = [], [], 0
    for e, _lose in ((1, 0), (2, 2), (3, 5)):
        for k in range(5 if e != 3 else 4):
            tid += 1
            x = tender(tid, entity=e)
            if e == 1 and k == 0:
                x.closing_date, x.estimate_minor = None, None
            if e == 2:
                x.closing_date, x.estimate_minor = None, None
            if e == 3:
                x.method, x.published_date, x.closing_date, x.estimate_minor = "", None, None, None
            t.append(x)
            a.append(award(tid, tid))
    s = Snapshot(tenders=t, awards=a)
    comp = entity_completeness(s)
    assert comp[1] == (23, 25, 5) and comp[2] == (15, 25, 5)
    r = only(compute(s, REF, CFG), "I7")
    assert [x.subject_id for x in r] == [2] and r[0].inputs["completeness"] == 0.6


def test_i7_threshold_is_strictly_below_seventy_five_percent():
    # 4 tenders x 4 fields (active, no award field): need exactly 75% -> 12/16 passes; build 5 tenders: 5x4=20, 15 pass = 75%
    t = [tender(i, status="active") for i in range(1, 6)]
    for x in t[:5]:
        x.estimate_minor = None  # each loses 1 of 4 => 15/20 = 0.75
    assert only(compute(Snapshot(tenders=t), REF, CFG), "I7") == []
    t[0].closing_date = None  # 14/20 = 0.70
    assert len(only(compute(Snapshot(tenders=t), REF, CFG), "I7")) == 1


# ---------------------------------------------------------------- I8
def test_i8_requires_more_than_thirty_days_past_end_and_no_completion():
    ends = {1: "2026-10-28", 2: "2026-10-27", 3: "2026-10-27", 4: "2026-11-30"}   # 30 days, 31 days, 31 days(done), future
    s = Snapshot(tenders=[tender(i) for i in ends], awards=[award(i, i) for i in ends],
                 contracts=[contract(i, i, i, end=e, done=(i == 3)) for i, e in ends.items()])
    r = only(compute(s, REF, CFG), "I8")
    assert [x.subject_id for x in r] == [2] and r[0].inputs["days_overdue"] == 31


# ---------------------------------------------------------------- reproducibility
def test_calculations_are_reproducible_and_versioned(app_db):
    with SessionLocal() as db:
        run = run_indicators(db, REF)
        assert run.methodology_version == CFG["methodology_version"] and run.config == CFG and run.config_hash == config_hash(CFG)
        ok, msg = verify_run(db, run)
        assert ok, msg
        again = run_indicators(db, REF)
        assert again.result_hash == run.result_hash and again.data_fingerprint == run.data_fingerprint
        stored = db.query(m.IndicatorResult).filter_by(run_id=run.id).count()
        assert stored == run.result_count > 0
        # a different threshold gives a different, differently-hashed result set (config is part of the record)
        cfg2 = {**CFG, "I6": {"min_extensions": 1}}
        r3 = run_indicators(db, REF, cfg2)
        assert r3.config_hash != run.config_hash and r3.result_hash != run.result_hash
        # data change is detected, not silently re-hashed
        run_current = run_indicators(db, REF)
        db.query(m.Contract).filter_by(id=1).update({"end_date": "2030-01-01"})
        db.commit()
        ok2, msg2 = verify_run(db, run_current)
        assert not ok2 and "fingerprint" in msg2


def test_hash_helpers_are_stable():
    s = Snapshot(tenders=[tender(1)])
    assert fingerprint(s) == fingerprint(Snapshot(tenders=[tender(1)]))
    assert result_hash([]) == result_hash([])


@pytest.mark.parametrize("ind,subject", [("I1", 12), ("I3", 7), ("I5", 9), ("I6", 7), ("I8", 7)])
def test_demo_dataset_expected_instances(app_db, ind, subject):
    with SessionLocal() as db:
        rows = db.query(m.IndicatorResult).filter_by(indicator=ind, subject_id=subject).all()
        assert len(rows) == 1 and rows[0].explanation and rows[0].inputs is not None

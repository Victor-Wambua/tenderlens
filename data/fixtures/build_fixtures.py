"""Builds the SYNTHETIC OCDS-shaped fixture used for tests and demonstration.

Every entity, supplier, tender and amount below is fictional (identifier scheme KE-SYN-*).
It is NOT PPRA data and carries no relation to any real organisation.
Run: uv run python data/fixtures/build_fixtures.py
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

REF = date(2026, 11, 27)
OUT = Path(__file__).parent
rnd = random.Random(20261127)

ENTITIES = [
    ("E01", "Ziwa Basin Water Works Co.", "Kisumu", "Water"),
    ("E02", "Highland Rural Roads Directorate", "Nyeri", "Roads"),
    ("E03", "Pwani Ports & Jetties Agency", "Mombasa", "Transport"),
    ("E04", "Savanna Health Services Board", "Narok", "Health"),
    ("E05", "Rift Schools Infrastructure Unit", "Nakuru", "Education"),
    ("E06", "Mlima Municipal Services Board", "Nairobi", "Urban services"),
    ("E07", "Kaskazini Irrigation Authority", "Turkana", "Agriculture"),
    ("E08", "Bandari Ward Development Committee", "Kilifi", "Local development"),
    ("E09", "Tana Energy Distribution Unit", "Garissa", "Energy"),
    ("E10", "Nyika Assembly Service Board", "Machakos", "Governance / ICT"),
]
SUPPLIERS = [
    ("S01", "Kilele Civil Works Ltd", "Nyeri"), ("S02", "Maji Bora Engineering Ltd", "Kisumu"),
    ("S03", "Sahara Medical Supplies Ltd", "Nairobi"), ("S04", "Jenga Pamoja Contractors", "Nakuru"),
    ("S05", "Nuru Digital Systems Ltd", "Machakos"), ("S06", "Mwangaza Solar Partners", "Garissa"),
    ("S07", "Tulivu Consultants LLP", "Nairobi"), ("S08", "Baraka School Furnishers", "Nakuru"),
    ("S09", "Kasi Logistics Ltd", "Mombasa"), ("S10", "Zuri Print & Stationery", "Kisumu"),
]
CAT = {"Water": "works", "Roads": "works", "Transport": "services", "Health": "goods", "Education": "goods",
       "Urban services": "services", "Agriculture": "works", "Local development": "works",
       "Energy": "goods", "Governance / ICT": "services"}
SUP_FOR = {"E01": "S02", "E02": "S01", "E03": "S09", "E04": "S03", "E05": "S08", "E06": "S07",
           "E07": "S04", "E08": "S04", "E09": "S06", "E10": "S05"}


def iso(d: date) -> str:
    return d.isoformat() + "T00:00:00Z"


releases: list[dict] = []
counter = 0


def party_buyer(e):
    return {"id": f"KE-SYN-PE-{e[0]}", "name": e[1], "roles": ["buyer"],
            "identifier": {"scheme": "KE-SYN-PE", "id": e[0]}, "address": {"region": e[2], "countryName": "Kenya"}}


def party_sup(s):
    return {"id": f"KE-SYN-SUP-{s[0]}", "name": s[1], "roles": ["supplier"],
            "identifier": {"scheme": "KE-SYN-REG", "id": f"PVT-SYN-{s[0][1:]}"}, "address": {"region": s[2]}}


def make(e, s, *, title, status, method="Open tender", est=None, award_value=None, awarded=None,
         bidders=None, closing=None, published=None, with_award=True, with_contract=True,
         end=None, completion=False, variations=(), extensions=(), est_missing=False,
         award_missing_value=False, empty_award_on_complete=False, sector=None, cat=None, no_method=False):
    global counter
    counter += 1
    ocid = f"ocds-syn001-{counter:04d}"
    sector = sector or e[3]
    cat = cat or CAT[e[3]]
    published = published or (REF - timedelta(days=rnd.randint(200, 420)))
    closing = closing or (published + timedelta(days=21))
    base = {"ocid": ocid, "language": "en", "initiationType": "tender", "buyer": {"id": f"KE-SYN-PE-{e[0]}", "name": e[1]},
            "parties": [party_buyer(e)]}
    tender = {"id": f"T{counter:04d}", "title": title, "description": f"{title} (synthetic record).", "status": status,
              "mainProcurementCategory": cat, "procurementMethod": "open" if method == "Open tender" else "limited",
              "procurementMethodDetails": method,
              "tenderPeriod": {"startDate": iso(published), "endDate": iso(closing)},
              "items": [{"id": "1", "description": title, "classification": {"scheme": "KE-SYN-SECTOR", "description": sector}}]}
    if no_method:
        for k in ("procurementMethod", "procurementMethodDetails"):
            tender.pop(k)
    if not est_missing and est is not None:
        tender["value"] = {"amount": est, "currency": "KES"}
    if bidders is not None:
        tender["numberOfTenderers"] = bidders
    rel = dict(base, id=f"{ocid}-01", date=iso(published), tag=["tender"], tender=tender)
    out = [rel]
    if with_award and not empty_award_on_complete and awarded is not None:
        sup = party_sup(s)
        award = {"id": f"A{counter:04d}", "status": "active", "date": iso(awarded),
                 "suppliers": [{"id": sup["id"], "name": sup["name"]}]}
        if not award_missing_value and award_value is not None:
            award["value"] = {"amount": award_value, "currency": "KES"}
        r2 = dict(base, id=f"{ocid}-02", date=iso(awarded), tag=["tender", "award"], tender=tender,
                  awards=[award], parties=base["parties"] + [sup])
        out.append(r2)
        if with_contract and award_value is not None:
            signed = awarded + timedelta(days=14)
            cend = end or (signed + timedelta(days=240))
            contract = {"id": f"C{counter:04d}", "awardID": award["id"], "status": "active", "dateSigned": iso(signed),
                        "value": {"amount": award_value, "currency": "KES"},
                        "period": {"startDate": iso(signed), "endDate": iso(cend)}}
            if completion:
                contract["status"] = "closed"
                contract["documents"] = [{"id": "d1", "documentType": "completionCertificate", "title": "Completion certificate (synthetic)",
                                          "datePublished": iso(cend)}]
            r3 = dict(base, id=f"{ocid}-03", date=iso(signed), tag=["tender", "award", "contract"], tender=tender,
                      awards=[award], contracts=[contract], parties=r2["parties"])
            out.append(r3)
            cur_val, cur_end, k = award_value, cend, 4
            prev = contract
            for pct in variations:
                cur_val = int(round(cur_val + award_value * pct))
                chg = dict(prev, value={"amount": cur_val, "currency": "KES"},
                           amendments=[{"id": f"am{k}", "date": iso(signed + timedelta(days=60 * (k - 3))), "rationale": "Scope adjustment (synthetic)"}])
                out.append(dict(base, id=f"{ocid}-0{k}", date=iso(signed + timedelta(days=60 * (k - 3))), tag=["contractAmendment"],
                                tender=tender, awards=[award], contracts=[chg], parties=r2["parties"]))
                prev, k = chg, k + 1
            for days in extensions:
                cur_end = cur_end + timedelta(days=days)
                chg = dict(prev, period={"startDate": iso(signed), "endDate": iso(cur_end)},
                           amendments=[{"id": f"am{k}", "date": iso(signed + timedelta(days=60 * (k - 3))), "rationale": "Time extension (synthetic)"}])
                out.append(dict(base, id=f"{ocid}-0{k}", date=iso(signed + timedelta(days=60 * (k - 3))), tag=["contractAmendment"],
                                tender=tender, awards=[award], contracts=[chg], parties=r2["parties"]))
                prev, k = chg, k + 1
    releases.extend(out)
    return ocid


def d(days_ago):
    return REF - timedelta(days=days_ago)


E = {e[0]: e for e in ENTITIES}
S = {s[0]: s for s in SUPPLIERS}
M = 1_000_000

# --- Scenario A: repeated awards to one supplier (I2): S01 wins 4 of E02's 6 awards within 12 months (value share > 40%)
for i, (val, ago) in enumerate([(52 * M, 300), (47 * M, 240), (61 * M, 170), (38 * M, 90)]):
    make(E["E02"], S["S01"], title=f"Rural road grading lot {i + 1}", status="complete", est=val + 3 * M, award_value=val,
         awarded=d(ago), bidders=4, published=d(ago + 35), completion=True, end=d(ago - 200))
for i, (val, ago) in enumerate([(18 * M, 280), (22 * M, 150)]):
    make(E["E02"], S["S02"] if i == 0 else S["S04"], title=f"Culvert replacement package {i + 1}", status="complete", est=val + M,
         award_value=val, awarded=d(ago), bidders=5, published=d(ago + 30), completion=True, end=d(ago - 200))

# --- Scenario B: large variations + repeated extensions + no completion record (I3, I6, I8)
BIG = make(E["E01"], S["S02"], title="Lakeside water supply extension", status="complete", est=175 * M,
           award_value=170 * M, awarded=d(420), bidders=6, published=d(460), end=d(250),
           variations=(0.082, 0.10), extensions=(60, 45))
make(E["E01"], S["S02"], title="Borehole rehabilitation Ziwa North", status="complete", est=26 * M, award_value=25 * M,
     awarded=d(200), bidders=5, published=d(235), completion=True, end=d(40))

# --- Scenario C: limited competition (I5)
ONE = make(E["E04"], S["S03"], title="Supply of surgical consumables", status="complete", est=34 * M, award_value=33 * M,
           awarded=d(150), bidders=1, published=d(185), completion=True, end=d(30))
make(E["E04"], S["S03"], title="Supply of laboratory reagents", status="complete", est=12 * M, award_value=11 * M,
     awarded=d(110), bidders=2, published=d(140), completion=True, end=d(10))
make(E["E04"], S["S03"], title="Framework for diagnostic imaging supplies", status="complete", est=20 * M, award_value=19 * M,
     awarded=d(80), bidders=2, published=d(115), method="Restricted tender", end=d(5), completion=True)  # restricted: I5 not computed

# --- Scenario D: missing publication info (I1)
MISS = make(E["E08"], S["S04"], title="Ward footbridge construction", status="complete", est=None, est_missing=True,
            award_value=6 * M, awarded=d(120), bidders=None, published=d(160), completion=True, end=d(20))
make(E["E08"], S["S04"], title="Ward market shed", status="complete", est=None, est_missing=True, award_value=None, award_missing_value=True,
     awarded=d(100), bidders=None, published=d(140), with_contract=False)
# E08 is a low-completeness entity (I7): sparse tenders without method/closing/value
for i in range(5):
    make(E["E08"], S["S04"], title=f"Ward grading job {i}", status="active", est=None, est_missing=True, awarded=None,
         with_award=False, published=d(60 + i), closing=d(30 - i), no_method=True)

# --- Scenario E: unusual pricing (I4): nine comparable ICT services awards, one at 3x median
for i in range(8):
    make(E["E10"], S["S05"] if i % 2 else S["S07"], title=f"ICT support services {i + 1}", status="complete", est=10 * M + i * 100_000,
         award_value=10 * M + i * 100_000, awarded=d(300 - i * 20), bidders=4, published=d(340 - i * 20), completion=True, end=d(40))
PRICE = make(E["E10"], S["S05"], title="ICT support services 9", status="complete", est=33 * M, award_value=33 * M,
             awarded=d(30), bidders=4, published=d(70), end=d(-200))

# --- Scenario F: quality issues
make(E["E03"], S["S09"], title="Jetty fendering works", status="complete", est=40 * M, empty_award_on_complete=True, published=d(200))
make(E["E06"], S["S07"], title="Municipal drainage survey", status="complete", est=9 * M, award_value=9 * M, awarded=d(170),
     bidders=3, published=d(205), with_contract=False)  # award without contract array
OUTLIER = make(E["E09"], S["S06"], title="Regional solar mini-grid framework", status="complete", est=9_000_000_000, award_value=9_000_000_000,
               awarded=d(260), bidders=3, published=d(300), end=d(-100))

# --- Open tenders (opportunity discovery)
for i, (eid, sec, ttl, closing_days) in enumerate([
        ("E09", None, "Supply of solar water pumps", 12), ("E07", None, "Irrigation canal desilting", 20),
        ("E05", None, "Supply of school desks", 5), ("E06", None, "Street lighting maintenance", 30),
        ("E01", None, "Pipe supply and fittings", 9), ("E10", None, "Network equipment supply", 15)]):
    make(E[eid], S[SUP_FOR[eid]], title=ttl, status="active", est=(5 + i * 3) * M, awarded=None, with_award=False,
         published=d(10 + i), closing=REF + timedelta(days=closing_days), bidders=None)

# --- Background awards for coverage
for i in range(10):
    eid = ["E01", "E03", "E05", "E06", "E07", "E09", "E10", "E04", "E02", "E06"][i]
    val = rnd.randint(4, 40) * M
    make(E[eid], S[SUP_FOR[eid]] if i % 2 else S[f"S{(i % 10) + 1:02d}"], title=f"Routine procurement {i + 1}", status="complete",
         est=val + M, award_value=val, awarded=d(rnd.randint(40, 330)), bidders=rnd.randint(3, 7),
         published=d(rnd.randint(360, 400)), completion=True, end=d(rnd.randint(1, 30)))

with open(OUT / "synthetic-ocds-releases.jsonl", "w") as f:
    for r in releases:
        f.write(json.dumps(r, sort_keys=True) + "\n")

# small release package (package format) with envelope metadata
pkg = {"uri": "https://example.invalid/synthetic/package.json", "version": "1.1", "publishedDate": iso(REF),
       "publisher": {"name": "Synthetic publisher (test fixture)"}, "releases": [r for r in releases if r["ocid"] in {"ocds-syn001-0001", "ocds-syn001-0002"}]}
(OUT / "synthetic-ocds-package.json").write_text(json.dumps(pkg, indent=1, sort_keys=True))
print(len(releases), "releases;", counter, "tenders;", "BIG", BIG, "ONE", ONE, "MISS", MISS, "PRICE", PRICE, "OUTLIER", OUTLIER)

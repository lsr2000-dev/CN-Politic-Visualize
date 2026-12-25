"""Executable design examples, isolated from the application and published data."""
import sqlite3
from pathlib import Path

import pytest


@pytest.fixture
def db():
    connection = sqlite3.connect(":memory:")
    schema = Path(__file__).resolve().parents[2] / "docs" / "temporal-model.sql"
    connection.executescript(schema.read_text(encoding="utf-8"))
    connection.executescript("""
        INSERT INTO officers VALUES (1,'test-1','同名'),(2,'test-2','同名');
        INSERT INTO organizations VALUES ('a'),('b'),('c'),('d');
        INSERT INTO sources VALUES (1,'虚构公报',NULL,NULL,'fixture','2020-07-15');
        INSERT INTO bounds VALUES
          ('start','2020-01-01','2020-01-01','day'),('change','2020-07-01','2020-07-01','day'),
          ('end','2020-12-31','2020-12-31','day'),('month','2020-06-01','2020-06-30','month');
    """)
    yield connection
    connection.close()


def fact(db, key, kind):
    db.execute("INSERT INTO facts VALUES (?,?,'provisional')", (key, kind))


def period(db, key, kind, start="start", end="end", offset=0):
    fact(db, key, kind)
    db.execute("INSERT INTO periods VALUES (?,?,?,?,?)",
               (key, start, end, offset, "bounded" if end else "open"))


def test_two_careers_one_post_and_reorganization(db):
    period(db, "study", "resume", "month")
    db.execute("INSERT INTO resume_entries VALUES ('study',1,'education','d','在职学习',NULL,NULL)")
    assert db.execute("SELECT start_min,start_max FROM windows WHERE fact_id='study'").fetchone() == (
        "2020-06-01", "2020-06-30")
    db.execute("INSERT INTO positions VALUES (4,'position-4','seat-4')")
    for org in ("a", "b", "c"):
        period(db, org, "life", "change" if org == "c" else "start",
               "end" if org == "c" else "change", 0 if org == "c" else -1)
        db.execute("INSERT INTO organization_lives VALUES (?,?)", (org, org))
    fact(db, "reform", "action")
    db.execute("INSERT INTO actions VALUES ('reform','merge',NULL,'change',NULL,NULL)")
    for org in ("a", "b", "c"):
        db.execute("INSERT INTO change_participants VALUES ('reform',?,?)",
                   (org, "successor" if org == "c" else "predecessor"))
    for org in ("a", "b"):
        fact(db, "edge-" + org, "succession")
        db.execute("INSERT INTO successions VALUES (?,'reform',?,'c','full')", ("edge-" + org, org))
    assert db.execute("SELECT count(*) FROM tenures").fetchone() == (0,)
    # Independent evidence for continuity of the post and change of its holder.
    for oid, org in [(1, "a"), (2, "c")]:
        for kind in ("post", "tenure"):
            period(db, kind + org, kind, "start" if oid == 1 else "change",
                   "change" if oid == 1 else "end", -1 if oid == 1 else 0)
        db.execute("INSERT INTO position_versions VALUES (?,4,?,NULL,'主任','single',1)", ("post"+org, org))
        db.execute("INSERT INTO tenures VALUES (?,?,?,4,NULL,NULL,0,0,0,1)", (oid, "tenure"+org, oid))
        db.execute("INSERT INTO evidence VALUES (?,1,'start',?,'supports')", ("tenure"+org, org))
    for day, expected in [("2020-06-30", ("a", 1)), ("2020-07-01", ("c", 2))]:
        assert db.execute("""
            SELECT v.organization_id,t.officer_id FROM position_versions v JOIN tenures t USING(position_id)
            JOIN windows p ON p.fact_id=v.id JOIN windows w ON w.fact_id=t.fact_id
            WHERE :day BETWEEN p.start_max AND p.end_min AND :day BETWEEN w.start_max AND w.end_min
        """, {"day": day}).fetchall() == [expected]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_committee_without_profile_and_later_binding(db):
    period(db, "term", "term")
    db.execute("INSERT INTO terms VALUES ('term','a','regular',1)")
    db.executescript("""
        INSERT INTO term_roles VALUES ('term','member',1),('term','alternate',1);
        INSERT INTO mandates VALUES ('m','term'),('old','term'),('added','term'),('replacement','term');
    """)
    for key, mandate, seq, transition, role, when, replaces in [
        ("x", "m", 1, "elect", "alternate", "start", None),
        ("y", "m", 2, "promote", "member", "change", None),
        ("z", "old", 1, "elect", "member", "start", None),
        ("exit", "old", 2, "leave", None, "change", None),
        ("plus", "added", 1, "co_opt", "member", "change", None),
        ("by", "replacement", 1, "by_elect", "member", "change", "old"),
    ]:
        fact(db, key, "action")
        fact(db, "line-"+key, "membership")
        db.execute("INSERT INTO actions VALUES (?,'selection',NULL,?,NULL,'a')", (key, when))
        db.execute("INSERT INTO membership_actions VALUES (?,?,?,?,?,?,?)",
                   ("line-"+key, key, mandate, seq, transition, role, replaces))
    db.execute("INSERT INTO roster_entries VALUES ('entry',1,'alternate',1,'同名','line-x')")
    query = "SELECT role,officer_id FROM membership_segments WHERE mandate_id='m' AND ? BETWEEN start_date AND end_date"
    assert db.execute(query, ("2020-06-30",)).fetchall() == [("alternate", None)]
    assert db.execute(query, ("2020-07-01",)).fetchall() == [("member", None)]
    fact(db, "link", "binding")
    db.execute("INSERT INTO mandate_bindings VALUES ('m','link',2)")
    assert db.execute(query, ("2020-07-01",)).fetchall() == [("member", 2)]
    assert db.execute("SELECT count(*) FROM membership_segments WHERE '2020-07-01' BETWEEN start_date AND end_date").fetchone() == (3,)
    db.execute("UPDATE membership_actions SET role_after='member' WHERE id='line-x'")
    assert db.execute("SELECT id FROM invalid_membership_actions").fetchall() == [("line-y",)]
    assert db.execute(query, ("2020-07-01",)).fetchall() == []


def test_reelection_starts_a_new_mandate_without_carrying_over_members(db):
    period(db, "term1", "term", end="change", offset=-1)
    period(db, "term2", "term", start="change")
    db.executescript("""
        INSERT INTO terms VALUES ('term1','a','regular',1),('term2','a','regular',2);
        INSERT INTO term_roles VALUES ('term1','member',2),('term2','member',1);
        INSERT INTO mandates VALUES ('first','term1'),('out','term1'),('second','term2');
    """)
    for key, when in [("vote1", "start"), ("vote2", "change")]:
        fact(db, key, "action")
        db.execute("INSERT INTO actions VALUES (?,'selection',NULL,?,NULL,'a')", (key, when))
    for mid, vote, oid in [("first", "vote1", 1), ("out", "vote1", 2), ("second", "vote2", 1)]:
        fact(db, "line-" + mid, "membership")
        fact(db, "link-" + mid, "binding")
        db.execute("INSERT INTO membership_actions VALUES (?,?,?,1,'elect','member',NULL)",
                   ("line-" + mid, vote, mid))
        db.execute("INSERT INTO mandate_bindings VALUES (?,?,?)", (mid, "link-" + mid, oid))
    query = """SELECT term_id,mandate_id,officer_id FROM membership_segments
               WHERE ? BETWEEN start_date AND end_date ORDER BY officer_id"""
    assert db.execute(query, ("2020-06-30",)).fetchall() == [
        ("term1", "first", 1), ("term1", "out", 2)]
    assert db.execute(query, ("2020-07-01",)).fetchall() == [("term2", "second", 1)]


def test_simultaneous_guidance_and_temporal_cycle(db):
    for key, start, end, offset, src, dst, kind in [
        ("ab", "start", "change", -1, "a", "b", "administrative_parent"),
        ("ba", "change", None, 0, "b", "a", "administrative_parent"),
        ("cb", "start", None, 0, "c", "b", "guidance"),
        ("db", "start", None, 0, "d", "b", "leadership"),
    ]:
        period(db, key, "relation", start, end, offset)
        db.execute("INSERT INTO organization_relations VALUES (?,?,?,?, 'general')", (key, src, dst, kind))
    assert not db.execute("SELECT * FROM hierarchy_cycles").fetchall()
    db.execute("UPDATE periods SET last_offset=0 WHERE fact_id='ab'")
    assert db.execute("SELECT DISTINCT lo,hi FROM hierarchy_cycles").fetchall() == [
        ("2020-07-01", "2020-07-01")]

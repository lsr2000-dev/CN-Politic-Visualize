-- HISTORICAL DESIGN FIXTURE — NOT PRODUCTION, NOT CURRENT CONTRACT.
-- 非生产、非当前契约：本文件仅作为统一时态模型的历史 SQLite 设计夹具，
-- 由后端设计测试在空内存库中运行；当前运行时契约以 dataset.json 的 temporal
-- 集合、backend/app/temporal/ 与 docs/term20-maintenance.md 为准。
-- 其中证据 stance、委员动作等枚举落后于当前实现，勿据此创建生产数据库。
--
-- Proposed logical contract. Run only in an empty in-memory SQLite database.
-- One snapshot per database. Entity columns unrelated to the examples are omitted.
PRAGMA foreign_keys = ON;
CREATE TABLE officers(id INTEGER PRIMARY KEY, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL);
CREATE TABLE organizations(id TEXT PRIMARY KEY NOT NULL);
CREATE TABLE regions(code TEXT PRIMARY KEY NOT NULL);
CREATE TABLE positions(
    id INTEGER PRIMARY KEY, position_uid TEXT NOT NULL UNIQUE, seat_id TEXT UNIQUE
);
CREATE TABLE sources(
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, publisher TEXT, url TEXT,
    source_type TEXT NOT NULL, published_at TEXT
);
CREATE TABLE facts(
    id TEXT PRIMARY KEY NOT NULL, kind TEXT NOT NULL,
    verification TEXT NOT NULL CHECK(verification IN ('verified','provisional','unverified','disputed'))
);
CREATE TABLE evidence(
    fact_id TEXT NOT NULL REFERENCES facts, source_id INTEGER NOT NULL REFERENCES sources,
    supports TEXT NOT NULL, locator TEXT NOT NULL DEFAULT '',
    stance TEXT NOT NULL CHECK(stance IN ('supports','contradicts')),
    PRIMARY KEY(fact_id,source_id,supports,locator,stance)
);
CREATE INDEX source_usage ON evidence(source_id, fact_id);

-- Both dates are inclusive limits on ONE uncertain date. No invented date for unknown.
CREATE TABLE bounds(
    id TEXT PRIMARY KEY NOT NULL, lo TEXT NOT NULL, hi TEXT NOT NULL,
    precision TEXT NOT NULL CHECK(precision IN ('day','month','year','range')),
    CHECK(lo <= hi AND (precision <> 'day' OR lo = hi))
);
CREATE TABLE periods(
    fact_id TEXT PRIMARY KEY NOT NULL REFERENCES facts,
    first_bound TEXT REFERENCES bounds, last_bound TEXT REFERENCES bounds,
    last_offset INTEGER NOT NULL DEFAULT 0 CHECK(last_offset IN (0,-1)),
    end_state TEXT NOT NULL CHECK(end_state IN ('bounded','open','unknown')),
    CHECK((end_state='bounded') = (last_bound IS NOT NULL)),
    CHECK(last_bound IS NOT NULL OR last_offset=0)
);
CREATE VIEW windows AS
SELECT p.fact_id, a.lo AS start_min,a.hi AS start_max,
       date(b.lo,p.last_offset || ' days') AS end_min,
       date(b.hi,p.last_offset || ' days') AS end_max,p.end_state
FROM periods p LEFT JOIN bounds a ON a.id=p.first_bound LEFT JOIN bounds b ON b.id=p.last_bound;
CREATE TABLE meetings(
    id TEXT PRIMARY KEY NOT NULL REFERENCES facts, organizer_id TEXT REFERENCES organizations,
    kind TEXT NOT NULL, opened_on TEXT NOT NULL, closed_on TEXT NOT NULL, CHECK(opened_on<=closed_on)
);
CREATE TABLE actions(
    id TEXT PRIMARY KEY NOT NULL REFERENCES facts, kind TEXT NOT NULL,
    decided_on TEXT REFERENCES bounds, effective_on TEXT REFERENCES bounds,
    meeting_id TEXT REFERENCES meetings, authority_id TEXT REFERENCES organizations
);
CREATE TABLE organization_lives(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, organization_id TEXT NOT NULL REFERENCES organizations
);
CREATE TABLE organization_versions(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, life_id TEXT NOT NULL REFERENCES organization_lives,
    name TEXT NOT NULL, short_name TEXT, rank_code TEXT, region_code TEXT REFERENCES regions
);
CREATE TABLE organization_aliases(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, organization_id TEXT NOT NULL REFERENCES organizations,
    name TEXT NOT NULL, kind TEXT NOT NULL
);
CREATE TABLE change_participants(
    action_id TEXT NOT NULL REFERENCES actions, organization_id TEXT NOT NULL REFERENCES organizations,
    role TEXT NOT NULL, PRIMARY KEY(action_id,organization_id,role)
);
CREATE TABLE successions(
    id TEXT PRIMARY KEY NOT NULL REFERENCES facts, action_id TEXT NOT NULL REFERENCES actions,
    predecessor_id TEXT NOT NULL REFERENCES organizations, successor_id TEXT NOT NULL REFERENCES organizations,
    scope TEXT NOT NULL, CHECK(predecessor_id<>successor_id),
    UNIQUE(action_id,predecessor_id,successor_id,scope)
);
CREATE TABLE organization_relations(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods,
    from_org TEXT NOT NULL REFERENCES organizations, to_org TEXT NOT NULL REFERENCES organizations,
    kind TEXT NOT NULL, scope TEXT NOT NULL, CHECK(from_org<>to_org)
);
CREATE INDEX outgoing ON organization_relations(from_org,kind);
CREATE INDEX incoming ON organization_relations(to_org,kind);
CREATE TABLE position_versions(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, position_id INTEGER NOT NULL REFERENCES positions,
    organization_id TEXT REFERENCES organizations, region_code TEXT REFERENCES regions,
    title TEXT NOT NULL, capacity_kind TEXT NOT NULL CHECK(capacity_kind IN ('single','plural','unknown')),
    capacity INTEGER CHECK(capacity>0), CHECK(capacity_kind<>'single' OR capacity IS 1)
);
CREATE INDEX position_by_org ON position_versions(organization_id,position_id);
CREATE TABLE tenures(
    id INTEGER PRIMARY KEY, fact_id TEXT NOT NULL UNIQUE REFERENCES periods,
    officer_id INTEGER NOT NULL REFERENCES officers, position_id INTEGER NOT NULL REFERENCES positions,
    appointment_id TEXT REFERENCES actions, exit_id TEXT REFERENCES actions,
    is_acting INTEGER NOT NULL CHECK(is_acting IN (0,1)),
    is_concurrent INTEGER NOT NULL CHECK(is_concurrent IN (0,1)),
    is_plural INTEGER NOT NULL CHECK(is_plural IN (0,1)),
    source_id INTEGER NOT NULL REFERENCES sources
);
CREATE INDEX career ON tenures(officer_id,position_id);
CREATE INDEX incumbents ON tenures(position_id,officer_id);
CREATE TABLE vacancies(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, position_id INTEGER NOT NULL REFERENCES positions,
    count INTEGER NOT NULL CHECK(count>0)
);
CREATE TABLE resume_entries(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, officer_id INTEGER NOT NULL REFERENCES officers,
    kind TEXT NOT NULL, organization_id TEXT REFERENCES organizations,
    reported_text TEXT NOT NULL, program TEXT, degree TEXT
);
CREATE TABLE resume_tenures(
    entry_id TEXT NOT NULL REFERENCES resume_entries, tenure_id INTEGER NOT NULL REFERENCES tenures,
    PRIMARY KEY(entry_id,tenure_id)
);
CREATE TABLE officer_events(
    id TEXT PRIMARY KEY NOT NULL REFERENCES actions, officer_id INTEGER NOT NULL REFERENCES officers
);
-- One body may serve many terms. A mandate is one continuous membership chain.
CREATE TABLE terms(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, organization_id TEXT NOT NULL REFERENCES organizations,
    series TEXT NOT NULL, ordinal INTEGER NOT NULL, UNIQUE(organization_id,series,ordinal)
);
CREATE TABLE term_roles(
    term_id TEXT NOT NULL REFERENCES terms, role TEXT NOT NULL, initial_count INTEGER CHECK(initial_count>=0),
    PRIMARY KEY(term_id,role)
);
CREATE TABLE identities(
    id INTEGER PRIMARY KEY, fact_id TEXT NOT NULL UNIQUE REFERENCES periods,
    person_id INTEGER NOT NULL REFERENCES officers, term_id TEXT NOT NULL REFERENCES terms,
    role TEXT NOT NULL
);
CREATE TABLE mandates(
    id TEXT PRIMARY KEY NOT NULL, term_id TEXT NOT NULL REFERENCES terms
);
CREATE TABLE mandate_bindings(
    mandate_id TEXT PRIMARY KEY NOT NULL REFERENCES mandates, fact_id TEXT NOT NULL UNIQUE REFERENCES facts,
    officer_id INTEGER NOT NULL REFERENCES officers
);
CREATE TABLE membership_actions(
    id TEXT PRIMARY KEY NOT NULL REFERENCES facts, action_id TEXT NOT NULL REFERENCES actions,
    mandate_id TEXT NOT NULL REFERENCES mandates, seq INTEGER NOT NULL CHECK(seq>=1),
    transition TEXT NOT NULL CHECK(transition IN
      ('elect','appoint','co_opt','by_elect','promote','change_role','leave')),
    role_after TEXT, replaces_id TEXT REFERENCES mandates,
    UNIQUE(mandate_id,seq), CHECK((transition='leave')=(role_after IS NULL)),
    CHECK(replaces_id IS NULL OR replaces_id<>mandate_id)
);
CREATE TABLE roster_entries(
    id TEXT PRIMARY KEY NOT NULL, source_id INTEGER NOT NULL REFERENCES sources, section TEXT NOT NULL,
    ordinal INTEGER NOT NULL CHECK(ordinal>0), printed_name TEXT NOT NULL,
    membership_action_id TEXT NOT NULL REFERENCES membership_actions,
    UNIQUE(source_id,section,ordinal)
);
CREATE TABLE member_status_periods(
    id TEXT PRIMARY KEY NOT NULL REFERENCES periods, mandate_id TEXT NOT NULL REFERENCES mandates,
    dimension TEXT NOT NULL, status TEXT NOT NULL, cause_id TEXT REFERENCES actions
);

CREATE VIEW invalid_membership_actions AS
WITH steps AS (
    SELECT x.*,m.term_id,d.lo,d.hi,w.start_min,w.end_max,
           lag(x.role_after) OVER seq_order AS previous_role,
           lag(d.lo) OVER seq_order AS previous_lo,
           row_number() OVER seq_order AS expected_seq
    FROM membership_actions x JOIN actions a ON a.id=x.action_id
    JOIN mandates m ON m.id=x.mandate_id JOIN windows w ON w.fact_id=m.term_id
    LEFT JOIN bounds d ON d.id=a.effective_on
    WINDOW seq_order AS (PARTITION BY x.mandate_id ORDER BY x.seq)
)
SELECT id,mandate_id FROM steps s WHERE seq<>expected_seq
    OR (seq=1)<>(transition IN ('elect','appoint','co_opt','by_elect'))
    OR (seq>1 AND previous_role IS NULL)
    OR (transition='promote' AND (previous_role<>'alternate' OR role_after<>'member'))
    OR (role_after IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM term_roles t WHERE t.term_id=s.term_id AND t.role=s.role_after))
    OR hi<start_min OR lo>end_max OR hi<=previous_lo;

-- Only for validated chains with exact dates. Never drop an imprecise intermediate
-- transition and extend its predecessor through the resulting gap.
CREATE VIEW membership_segments AS
WITH chain AS (
    SELECT m.id AS mandate_id,m.term_id,b.officer_id,x.id AS entry_id,x.role_after AS role,
           d.lo AS start_date,lead(d.lo) OVER (PARTITION BY m.id ORDER BY x.seq) AS next_start,
           min(CASE WHEN d.precision='day' THEN 1 ELSE 0 END) OVER (PARTITION BY m.id) AS exact_chain
    FROM membership_actions x JOIN actions a ON a.id=x.action_id
    JOIN mandates m ON m.id=x.mandate_id LEFT JOIN mandate_bindings b ON b.mandate_id=m.id
    LEFT JOIN bounds d ON d.id=a.effective_on
)
SELECT c.mandate_id,c.term_id,c.officer_id,c.entry_id,c.role,c.start_date,
       CASE WHEN next_start IS NULL THEN w.end_max ELSE date(next_start,'-1 day') END AS end_date
FROM chain c JOIN windows w ON w.fact_id=c.term_id
WHERE role IS NOT NULL AND exact_chain=1 AND w.start_min=w.start_max
  AND NOT EXISTS (SELECT 1 FROM invalid_membership_actions i WHERE i.mandate_id=c.mandate_id)
  AND (w.end_state='open' OR w.end_min=w.end_max);

-- Detect cycles in the primary hierarchy only when all edges coexist.
-- The release validator must separately review unknown and approximate dates.
CREATE VIEW hierarchy_cycles AS
WITH RECURSIVE edges AS (
    SELECT from_org AS src,to_org AS dst,start_max AS lo,
           CASE WHEN end_state='open' THEN '9999-12-31' ELSE end_min END AS hi
    FROM organization_relations r JOIN windows w ON r.id=w.fact_id WHERE r.kind='administrative_parent'
), paths(src,dst,lo,hi) AS (
    SELECT * FROM edges WHERE lo<=hi
    UNION
    SELECT p.src,e.dst,max(p.lo,e.lo),min(p.hi,e.hi) FROM paths p JOIN edges e ON p.dst=e.src
    WHERE max(p.lo,e.lo)<=min(p.hi,e.hi)
)
SELECT * FROM paths WHERE src=dst;

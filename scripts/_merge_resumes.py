#!/usr/bin/env python
"""Merge resume parts (scripts/_resume_parts/*.json) into central_seed.py (corrected)."""
import json, glob, re, sys

sys.path.insert(0, 'scripts')
from maintain_term20 import read_seed, render

SEED = 'scripts/central_seed.py'
END = '2026-10-29'
RESUME_START = '1920-01-01'


def source_type(pub):
    pub = pub or ''
    if any(k in pub for k in ('中国政府网', '外交部', '全国人大', '中央纪委', '中央军委')):
        return 'official'
    return 'official_media'


def norm_url(url):
    url = (url or '').strip()
    if url.startswith('http://'):
        url = 'https://' + url[7:]
    return url


def load_parts():
    parts = []
    for f in sorted(glob.glob('scripts/_resume_parts/*.json')):
        try:
            p = json.load(open(f, encoding='utf-8'))
            if p and p.get('entries'):
                parts.append(p)
        except Exception as e:
            print('SKIP', f, repr(e))
    return parts


def main():
    parts = load_parts()
    print('parts:', len(parts))
    raw = open(SEED, 'rb').read()
    text = raw.decode('utf-8')

    ids = [int(x) for x in re.findall(r'\{"id": (\d+),', text)]
    next_sid = max(ids) + 1

    new_sources = []
    new_entries = []
    for p in parts:
        oid = p['officer_id']
        sid = next_sid
        next_sid += 1
        pub = (p.get('source_publisher') or '官方简历').strip()
        url = norm_url(p.get('source_url'))
        new_sources.append(
            {"id": sid, "source_type": source_type(pub), "confidence": "verified",
             "publisher": pub, "title": "（简历）", "url": url})
        for e in p['entries']:
            kind = e.get('kind', 'work')
            sd = (e.get('start_date') or '').strip()
            ed = e.get('end_date')
            # drop undated / future-start entries
            if not sd or sd > END or sd < RESUME_START:
                continue
            if ed and ed > END:
                ed = None
            eid = "bio-%d-%s-%s" % (oid, sd.replace('-', '')[:6], kind)
            n = 2
            while any(x['id'] == eid for x in new_entries):
                eid = "bio-%d-%s-%s-%d" % (oid, sd.replace('-', '')[:6], kind, n)
                n += 1
            new_entries.append({
                'id': eid, 'officer_id': oid, 'source_id': sid, 'kind': kind,
                'reported_text': e.get('reported_text', ''), 'verified': True,
                'start_date': sd, 'start_precision': e.get('start_precision', 'year'),
                'end_date': ed, 'end_precision': None if ed is None else e.get('end_precision', 'year'),
                'locator': e.get('locator', ''),
            })

    print('new sources:', len(new_sources), 'new entries:', len(new_entries))

    # 1) insert sources before COUNCIL_PROFILES closing ']' (which precedes REFORM_SOURCE)
    anchor = ']\n\nREFORM_SOURCE = {'
    assert anchor in text, 'COUNCIL_PROFILES closing anchor not found'
    src_lines = []
    for s in new_sources:
        src_lines.append('    {"id": %d, "source_type": %r, "confidence": "verified",\n'
                         '     "publisher": %r, "title": %r, "url": %r},' %
                         (s['id'], s['source_type'], s['publisher'], s['title'], s['url']))
    src_block = '\n'.join(src_lines) + '\n'
    text = text.replace(anchor, src_block + anchor, 1)

    # 2) merge resume_entries + re-render TERM20_FACTS
    raw2 = text.encode('utf-8')
    head, facts, tail = read_seed(raw2)
    existing = facts.get('resume_entries', [])
    existing_ids = {e['id'] for e in existing}
    for e in new_entries:
        if e['id'] in existing_ids:
            continue
        existing.append(e)
        existing_ids.add(e['id'])
    facts['resume_entries'] = existing
    out = render(raw2, facts)
    open(SEED, 'wb').write(out)
    print('WROTE', SEED, len(raw), '->', len(out), 'bytes')


if __name__ == '__main__':
    main()

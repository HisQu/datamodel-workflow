#!/usr/bin/env python3
"""Short sanitized offline checks; all generated files stay in ignored corpus scratch."""
import copy
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import fetch
import fetch_gemini as gemini
import notes


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def fixture_frame(missing=False):
    body = '# Fictional fixture report\n\n## Scope\n\n' + ('Fictional source evidence. ' * 45)
    body += '[cite: 1]\n\n## Limits\n\nFixture only.'
    node = [None] * 18
    node[2] = 'Fictional fixture'
    node[4] = body
    node[5] = [] if missing else [[[['https://gstatic.com/icon',
                  'https://research.google/pubs/fixture?x=1&y=2', 'Fixture source'], 1]]]
    node[17] = [body]
    payload = ['# Irrelevant prompt\n' + ('UI text ' * 2000), node,
               'https://sites.google.com/view/fixture']
    frame = json.dumps([['wrb.fr', 'ujx1Bf', json.dumps(payload), None]], indent=2)
    return ")]}'\n\n" + str(len(frame)) + '\n' + frame + '\n', body


def main():
    frame, expected = fixture_frame()
    body, _, citations, urls = gemini.extract(frame)
    check(body == expected, 'must select structured report, not longer prompt')
    check(citations[1] == {('https://research.google/pubs/fixture?x=1&y=2', 'Fixture source')}, 'Google citation lost')
    check('https://sites.google.com/view/fixture' in urls and 'https://gstatic.com/icon' in urls, 'domain filter returned')
    for invalid in (fixture_frame(True)[0], frame[:70]):
        try:
            gemini.extract(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError('incomplete citation/frame accepted')

    pdf = b'%PDF-1.7\n' + b'0' * 21000 + b'\n%%EOF\n'
    check(fetch.valid_pdf(pdf), 'valid PDF signature rejected')
    for invalid in (b'<html>' + pdf, b'%PDF' + b'0' * 21000, pdf[:-20]):
        check(not fetch.valid_pdf(invalid), 'non-PDF or truncated PDF accepted')
    entry = {'key': 'fixture2026', 'area': 'agents', 'title': 'Fixture Source', 'year': 2026,
             'lit_ids': ['LIT-999'], 'source_type': 'paper', 'claim_verification': 'not-checked'}
    wrong = {'title': 'A different source', 'publication_year': 2026,
             'locations': [{'is_oa': True, 'pdf_url': 'https://example.org/wrong.pdf'}]}
    check(fetch.pdf_candidates(wrong, entry) == [], 'fuzzy match used for a PDF')
    closed = {'title': entry['title'], 'publication_year': 2026,
              'locations': [{'is_oa': False, 'pdf_url': 'https://example.org/closed.pdf'}]}
    check(fetch.pdf_candidates(closed, entry) == [], 'closed location accepted')
    publisher = dict(entry, pdf='https://publisher.example/source.pdf')
    check(fetch.pdf_candidates(None, publisher) == [], 'unproven publisher OA accepted')
    check(fetch.pdf_candidates(None, dict(publisher, pdf_is_oa=True)) == [publisher['pdf']], 'explicit OA declaration rejected')
    check(fetch.pdf_candidates(None, dict(entry, pdf='https://arxiv.org/pdf/fixture')) != [], 'OA repository rejected')
    check(fetch.curated_oa_pdf(dict(entry, oa_url='https://arxiv.org/html/2307.07697v6'))
          == 'https://arxiv.org/pdf/2307.07697v6', 'pinned arXiv version changed')
    check(fetch.curated_oa_pdf(dict(entry, oa_url='https://example.org/documentation')) is None,
          'documentation page treated as PDF')
    for url in ('file:///C:/private.pdf', 'http://example.org/a.pdf', 'https://127.0.0.1/x', 'https://user:pass@example.org/x'):
        try:
            fetch.public_url(url)
        except ValueError:
            pass
        else:
            raise AssertionError('non-public URL accepted')
    authored = {'title': 'Verified title', 'citation_verification': {'status': 'checked'},
                'claim_verification': 'contradicted', 'reading_status': 'abstract-only'}
    before = copy.deepcopy(authored)
    merged = fetch.curated_metadata(entry, authored)
    check(all(merged[k] == v for k, v in authored.items()) and authored == before, 'curated verification overwritten')
    check(notes.refresh_text('Authored without markers', 'replacement') == 'Authored without markers', 'unmarked note overwritten')
    check(notes.front_matter('---\nstatus: "skimmed"\n---\n')['status'] == 'skimmed', 'quoted catalog status not parsed')

    scratch = fetch.contained(fetch.HERE, 'corpus')
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='offline-checks-', dir=scratch) as tmp:
        root = fetch.contained(scratch, tmp)
        target = root / 'download.pdf'
        outcomes = []
        with patch.object(fetch, 'get', return_value=b'<html>sign in</html>'):
            check(fetch.download_pdf(['https://example.org/x'], target, outcomes) is None, 'HTML written as PDF')
        check(not target.exists() and outcomes[0]['status'] == 'not_pdf', 'download outcome missing')
        with patch.object(fetch, 'get', return_value=pdf):
            check(fetch.download_pdf(['https://example.org/x'], target) is not None, 'valid fixture download failed')
        (root / 'papers.toml').write_text('[[paper]]\nkey="fixture2026"\narea="agents"\ntitle="Fixture Source"\nyear=2026\nsource_type="software"\nlit_ids=["LIT-999"]\n', encoding='utf-8')
        meta = root / 'meta' / 'fixture2026.json'
        meta.parent.mkdir()
        fetch.write_metadata(meta, authored)
        with patch.object(fetch, 'get', side_effect=AssertionError('unexpected network call')):
            fetch.retrieve(dict(entry, source_type='software'), root=root)
        stored = json.loads(meta.read_text(encoding='utf-8'))
        check(all(stored[k] == v for k, v in authored.items()), 'metadata-only retrieval changed curated fields')
        with patch.object(fetch, 'get', side_effect=AssertionError('unexpected network call')):
            fetch.retrieve(entry, root=root, finder=lambda _: wrong)
        stored = json.loads(meta.read_text(encoding='utf-8'))
        check(all(stored[k] == v for k, v in authored.items()), 'fuzzy discovery changed curated review')
        check(stored['enrichment']['openalex']['events'][0]['identity_verified'] is False,
              'fuzzy discovery not labeled as unverified')
        notes.main(root)
        note = root / 'wiki' / 'papers' / 'agents' / 'fixture2026.md'
        text = notes.read_exact(note)
        check('LIT-999' in text and 'claim_verification' in text and 'abstract-only' in text, 'review fields missing from header')
        handwritten = '\r\n## Handwritten\r\nKeep exact scope and [[LIT-999]] citation.\r\n'
        text = text.replace('status: unread', 'status: skimmed') + handwritten
        notes.write_exact(note, text)
        notes.main(root)
        first = note.read_bytes()
        index = (root / 'wiki' / 'Papers by area.md').read_bytes()
        notes.main(root)
        check(first == note.read_bytes() and index == (root / 'wiki' / 'Papers by area.md').read_bytes(), 'notes generation not idempotent')
        check(first.endswith(handwritten.encode()) and b'status: skimmed' in first, 'authored body/read status changed')
    print('PASS: RPC frames/Google citations; PDF signature/OA gates; immutable curated review; metadata-only documents/software; exact authored body and note/index idempotence.')


if __name__ == '__main__':
    main()

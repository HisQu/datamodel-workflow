#!/usr/bin/env python3
# Origin: OWL-RS/literature/tools/fetch_s2.py; adapted for DMW 2026-10-19.
"""Semantic Scholar fallback: metadata discovery, optional single-key OA PDF.

python tools/fetch_s2.py KEY
python tools/fetch_s2.py KEY --download
No Springer DOI construction, institutional access, cookies or contact parameters.
"""
import argparse
import json
import urllib.parse
from difflib import SequenceMatcher
from fetch import HERE, get, norm, retrieve, load_entries


def semantic_scholar(entry):
    query = urllib.parse.quote(entry['title'])
    fields = 'title,year,authors,venue,externalIds,openAccessPdf'
    result = json.loads(get(f'https://api.semanticscholar.org/graph/v1/paper/search?query={query}&limit=5&fields={fields}'))
    best, score = None, 0.0
    for candidate in result.get('data', []):
        value = SequenceMatcher(None, norm(entry['title']), norm(candidate.get('title'))).ratio()
        if value > score:
            best, score = candidate, value
    if not best or score < 0.85:
        return None
    ids = best.get('externalIds') or {}
    oa = best.get('openAccessPdf') or {}
    # Adapt S2's response to the shared OA candidate policy, keeping its original provenance.
    return {'title': best.get('title'), 'publication_year': best.get('year'),
            'doi': ids.get('DOI'), 'semantic_scholar': best,
            'locations': [{'is_oa': True, 'pdf_url': oa['url']}] if oa.get('url') else []}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keys', nargs='+')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args(argv)
    if args.download and len(args.keys) != 1:
        parser.error('--download requires exactly one key; bulk PDF downloads are disabled')
    entries = {entry['key']: entry for entry in load_entries(HERE)}
    missing = set(args.keys) - entries.keys()
    if missing:
        parser.error(f'unknown keys: {sorted(missing)}')
    for key in args.keys:
        retrieve(entries[key], download=args.download, provider='semantic_scholar', finder=semantic_scholar)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

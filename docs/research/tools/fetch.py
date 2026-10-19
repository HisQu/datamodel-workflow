#!/usr/bin/env python3
# Origin: OWL-RS/literature/tools/fetch.py; adapted for DMW 2026-10-19.
"""Curated corpus metadata and optional single-key open-access PDF retrieval.

python tools/fetch.py                   # metadata only, no PDF downloads
python tools/fetch.py KEY --download    # one explicitly selected OA source
Discovery never replaces curated identity or verified metadata.
"""
from __future__ import annotations
import argparse
import copy
import ipaddress
import json
import re
import shutil
import subprocess
import time
import tomllib
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
UA = 'DMW-public-literature/1.0'
MAX_BYTES = 64 * 1024 * 1024


def contained(root, *parts):
    root = Path(root).resolve()
    path = root.joinpath(*parts).resolve()
    if not path.is_relative_to(root):
        raise ValueError('path escapes research root')
    return path


def public_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('only public HTTPS URLs without credentials are accepted')
    host = parsed.hostname.lower()
    if host == 'localhost' or host.endswith(('.localhost', '.local')):
        raise ValueError('local addresses are not public sources')
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return url
    if not address.is_global:
        raise ValueError('local addresses are not public sources')
    return url


class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url, binary=False, timeout=20):
    public_url(url)
    opener = urllib.request.build_opener(PublicRedirect())
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
            with opener.open(req, timeout=timeout) as response:
                data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError('response exceeds 64 MiB')
            return data if binary else data.decode('utf-8')
        except (OSError, TimeoutError):
            if attempt:
                raise
            time.sleep(1)


def norm(s):
    return re.sub(r'[^a-z0-9 ]', '', (s or '').lower())


def doi(value):
    return re.sub(r'^https?://(?:dx\.)?doi.org/', '', value or '', flags=re.I).lower()


def identity_verified(work, entry):
    if entry.get('doi') and work.get('doi'):
        return doi(entry['doi']) == doi(work['doi'])
    return (norm(work.get('title')) == norm(entry['title'])
            and (not entry.get('year') or work.get('publication_year') == entry['year']))


def openalex(title, year=None):
    query = urllib.parse.quote(title.replace(',', ' '))
    data = json.loads(get(f'https://api.openalex.org/works?filter=title.search:{query}&per_page=8'))
    best, score = None, 0.0
    for work in data.get('results', []):
        current = SequenceMatcher(None, norm(title), norm(work.get('title'))).ratio()
        if current > score:
            best, score = work, current
    return best if score >= 0.8 else None


def abstract(work):
    inv = work.get('abstract_inverted_index') or {}
    return ' '.join(word for _, word in sorted((pos, word) for word, positions in inv.items() for pos in positions))


def arxiv_pdf(title):
    query = urllib.parse.quote(f'ti:"{title}"')
    xml = ET.fromstring(get(f'https://export.arxiv.org/api/query?search_query={query}&max_results=3'))
    ns = {'a': 'http://www.w3.org/2005/Atom'}
    for item in xml.findall('a:entry', ns):
        name = ' '.join((item.findtext('a:title', '', ns)).split())
        if norm(name) != norm(title):
            continue
        for link in item.findall('a:link', ns):
            if link.get('title') == 'pdf':
                return link.get('href', '').replace('http://', 'https://')
    return None


def declared_pdfs(entry):
    value = entry.get('pdf', [])
    return value if isinstance(value, list) else [value] if value else []


def curated_oa_pdf(entry):
    url = entry.get('oa_url')
    if not url:
        return None
    parsed = urllib.parse.urlsplit(url)
    if parsed.path.lower().endswith('.pdf'):
        return url
    if parsed.hostname in {'arxiv.org', 'export.arxiv.org'}:
        match = re.fullmatch(r'/(?:html|abs|pdf)/([\w.\-/]+)', parsed.path)
        if match:
            return 'https://arxiv.org/pdf/' + match.group(1)
    return None  # An HTML documentation/landing page is not a PDF.


def known_oa_repository(url):
    host = urllib.parse.urlsplit(url).hostname or ''
    return host in {'arxiv.org', 'export.arxiv.org', 'ceur-ws.org', 'aclanthology.org',
                    'drops.dagstuhl.de', 'jmlr.org', 'www.jmlr.org', 'proceedings.mlr.press',
                    'eprints.illc.uva.nl', 'zenodo.org', 'www.vldb.org', 'vldb.org'}


def pdf_candidates(work, entry):
    urls = []
    curated = curated_oa_pdf(entry)
    if curated:
        urls.append(curated)
    # An arbitrary publisher URL is not evidence of OA, even when IP access returns a PDF.
    for url in declared_pdfs(entry):
        if known_oa_repository(url) or entry.get('pdf_is_oa') is True:
            urls.append(url)
    if work and identity_verified(work, entry):
        for loc in [work.get('best_oa_location')] + (work.get('locations') or []):
            if loc and loc.get('is_oa') is True and loc.get('pdf_url'):
                urls.append(loc['pdf_url'])
    return list(dict.fromkeys(urls))[:8]


def valid_pdf(data):
    return data.startswith(b'%PDF-') and len(data) > 20_000 and b'%%EOF' in data[-4096:]


def download_pdf(urls, target, outcomes=None):
    outcomes = outcomes if outcomes is not None else []
    for url in urls[:8]:
        try:
            data = get(url, binary=True)
            if not valid_pdf(data):
                outcomes.append({'url': url, 'status': 'not_pdf'})
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            outcomes.append({'url': url, 'status': 'downloaded'})
            return url
        except Exception as error:
            outcomes.append({'url': url, 'status': 'failed', 'error': f'{type(error).__name__}: {error}'})
    return None


def extract_text(pdf):
    exe = shutil.which('pdftotext')
    if not exe:
        return 'pdftotext_unavailable'
    try:
        result = subprocess.run([exe, '-layout', str(pdf), str(pdf.with_suffix('.txt'))],
                                capture_output=True, timeout=30)
        return 'extracted' if result.returncode == 0 else 'extraction_failed'
    except subprocess.TimeoutExpired:
        return 'extraction_timeout'


def curated_metadata(entry, previous):
    # Existing metadata can contain newer authored verification. Fill gaps only.
    meta = copy.deepcopy(previous)
    for field, value in entry.items():
        meta.setdefault(field, copy.deepcopy(value))
    return meta


def write_metadata(path, meta):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False, default=str) + '\n', encoding='utf-8')


def retrieve(entry, root=HERE, download=False, provider='openalex', finder=None):
    root = contained(HERE, root)
    key = entry['key']
    meta_path = contained(root, 'meta', f'{key}.json')
    previous = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else {}
    meta = curated_metadata(entry, previous)
    events = []
    work = None
    # Documents and software stay metadata-only unless they declare an OA PDF.
    academic = entry.get('source_type', 'paper') in {'paper', 'preprint', 'article', 'research_paper'}
    if academic:
        try:
            work = finder(entry) if finder else openalex(entry['title'], entry.get('year'))
            events.append({'provider': provider, 'status': 'candidate' if work else 'no_match',
                           'identity_verified': bool(work and identity_verified(work, entry)), 'candidate': work})
        except Exception as error:
            events.append({'provider': provider, 'status': 'failed', 'error': f'{type(error).__name__}: {error}'})
    target = contained(root, 'corpus', entry['area'], f'{key}.pdf')
    source = None
    text_status = None
    state = 'metadata_only'
    if download:
        if target.exists():
            state = 'existing_pdf' if valid_pdf(target.read_bytes()) else 'existing_invalid_pdf'
        else:
            urls = pdf_candidates(work, entry)
            if academic and not curated_oa_pdf(entry):
                try:
                    ax = arxiv_pdf(entry['title'])
                    if ax and known_oa_repository(ax):
                        urls.append(ax)
                except Exception as error:
                    events.append({'provider': 'arxiv', 'status': 'failed', 'error': str(error)})
            source = download_pdf(list(dict.fromkeys(urls)), target, events)
            state = 'downloaded' if source else 'no_open_pdf'
        if state in {'downloaded', 'existing_pdf'}:
            meta['local_pdf'] = target.relative_to(root).as_posix()
            if source:
                meta['pdf_source'] = source
            if not target.with_suffix('.txt').exists():
                text_status = extract_text(target)
            if target.with_suffix('.txt').exists():
                meta['fulltext'] = target.with_suffix('.txt').relative_to(root).as_posix()
    # Curated pdf URL remains in metadata when no local file exists; never call it a local copy.
    retrieval = {'status': state, 'checkedUTC': datetime.now(timezone.utc).isoformat(),
                 'events': events, 'text_status': text_status}
    discovery = meta.setdefault('enrichment', {})
    if not isinstance(discovery, dict):
        raise ValueError('existing enrichment field is not a dictionary; resolve manually')
    discovery[provider] = retrieval
    write_metadata(meta_path, meta)
    print(f'{key}: {state}; discovery={len(events)} events')
    return retrieval


def load_entries(root):
    with contained(root, 'papers.toml').open('rb') as handle:
        return tomllib.load(handle).get('paper', [])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('keys', nargs='*')
    parser.add_argument('--download', action='store_true', help='fetch one explicitly selected OA PDF')
    args = parser.parse_args(argv)
    if args.download and len(args.keys) != 1:
        parser.error('--download requires exactly one key; bulk PDF downloads are disabled')
    entries = load_entries(HERE)
    missing = set(args.keys) - {entry['key'] for entry in entries}
    if missing:
        parser.error(f'unknown keys: {sorted(missing)}')
    for entry in entries:
        if not args.keys or entry['key'] in args.keys:
            retrieve(entry, download=args.download)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

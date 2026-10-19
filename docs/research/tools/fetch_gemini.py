#!/usr/bin/env python3
# Origin: OWL-RS/literature/tools/fetch_gemini.py; adapted 2026-10-19.
"""Public Gemini ujx1Bf share capture. No cookies, credentials or personal API parameters."""
from __future__ import annotations
import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
UA = 'Mozilla/5.0 (public research share capture)'
LIMIT = 64 * 1024 * 1024


def inside(path):
    path = Path(path).resolve()
    if not path.is_relative_to(HERE):
        raise ValueError('paths must stay under docs/research')
    return path


def request(req):
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                data = response.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise ValueError('response exceeds 64 MiB')
                return data.decode('utf-8'), response.geturl()
        except (OSError, TimeoutError):
            if attempt:
                raise
            time.sleep(1)


def share_id(code):
    req = urllib.request.Request(f'https://share.gemini.google/{code}', headers={'User-Agent': UA})
    _, final = request(req)
    match = re.search(r'https://gemini\.google\.com/share/([0-9a-f]+)', final)
    if not match:
        raise ValueError('public share did not resolve to a Gemini share ID')
    return match.group(1), final


def fetch(sid):
    url = ('https://gemini.google.com/_/BardChatUi/data/batchexecute?rpcids=ujx1Bf'
           f'&source-path=%2Fshare%2F{sid}&hl=en-US&rt=c')
    body = urllib.parse.urlencode({'f.req': json.dumps([
        [['ujx1Bf', json.dumps([None, sid]), None, 'generic']]])})
    req = urllib.request.Request(url, data=body.encode(), headers={
        'User-Agent': UA, 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
        'Origin': 'https://gemini.google.com', 'Referer': f'https://gemini.google.com/share/{sid}'})
    return request(req)[0]


def payloads(text):
    """Decode complete wrb.fr frames; tolerate multiline JSON and length prefixes."""
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        start = text.find('[', pos)
        if start < 0:
            break
        try:
            arr, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            pos = start + 1
            continue
        pos = end
        for item in arr:
            if (isinstance(item, list) and len(item) > 2 and item[0] == 'wrb.fr'
                    and item[1] == 'ujx1Bf' and isinstance(item[2], str)):
                yield json.loads(item[2])


def walk(x):
    yield x
    if isinstance(x, list):
        for value in x:
            yield from walk(value)
    elif isinstance(x, dict):
        for value in x.values():
            yield from walk(value)


def strings(x, out):
    out.extend(value for value in walk(x) if isinstance(value, str))


def urls_in(values):
    urls = set()
    for value in values:
        if re.fullmatch(r'https?://\S+', value):
            urls.add(value)
        else:
            urls.update(re.findall(r'https?://[^\s\"\'<>\)\]]+', value))
    return sorted(urls)  # No Google, gstatic or other domain filter.


def extract(text):
    frames = list(payloads(text))
    if not frames:
        raise ValueError('no complete ujx1Bf frame')
    reports = {}
    for frame in frames:
        for node in walk(frame):
            # Observed report schema: title [2], Markdown [4], repeated body [17][0].
            if not (isinstance(node, list) and len(node) > 17 and isinstance(node[2], str)
                    and isinstance(node[4], str) and isinstance(node[17], list)
                    and node[17] and node[17][0] == node[4]):
                continue
            body = node[4]
            if not (body.startswith('# ') and len(body) > 1000
                    and len(re.findall(r'(?m)^## ', body)) >= 2
                    and re.search(r'\[cite: [\d, ]+\]', body)):
                continue
            reports[body] = node
    if len(reports) != 1:
        raise ValueError(f'expected one validated report body, found {len(reports)}; inspect raw data')
    body, node = next(iter(reports.items()))
    citations = {}
    for value in walk(node[5]):
        if (isinstance(value, list) and len(value) >= 2 and isinstance(value[0], list)
                and value[0] and isinstance(value[0][0], str)
                and value[0][0].startswith('https://') and type(value[1]) is int):
            detail, number = value[:2]
            if len(detail) > 2 and isinstance(detail[1], str):
                citations.setdefault(number, set()).add((detail[1], str(detail[2])))
    required = {int(n) for group in re.findall(r'\[cite: ([\d, ]+)\]', body)
                for n in re.findall(r'\d+', group)}
    missing = required - citations.keys()
    if missing:
        raise ValueError(f'report has unresolved citation IDs: {sorted(missing)}')
    values = [v for frame in frames for v in walk(frame) if isinstance(v, str)]
    return body, node[2], citations, urls_in(values)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('code')
    parser.add_argument('out')
    parser.add_argument('--from-raw', type=Path)
    parser.add_argument('--source-label', help='supplied source label, independent of actual fetch date')
    args = parser.parse_args(argv)
    code = args.code.rstrip('/').rsplit('/', 1)[-1]
    if not re.fullmatch(r'[A-Za-z0-9_-]+', code):
        parser.error('invalid public share code')
    out = inside(args.out)
    scratch = HERE / 'corpus' / 'gemini-rpc'
    scratch.mkdir(parents=True, exist_ok=True)
    status_path = scratch / f'{code}.status.json'
    status = {'sourceURL': f'https://share.gemini.google/{code}',
              'fetchedUTC': datetime.now(timezone.utc).isoformat(), 'status': 'failed'}
    if args.source_label:
        status['sourceLabel'] = args.source_label
    try:
        if args.from_raw:
            raw = inside(args.from_raw).read_text(encoding='utf-8')
            source_file = scratch / f'{code}.source.json'
            if source_file.exists():
                status.update(json.loads(source_file.read_text(encoding='utf-8')))
            status['capture_mode'] = 'replay of retained public RPC'
        else:
            sid, final = share_id(code)
            status.update({'resolvedURL': final, 'share_id': sid})
            raw = fetch(sid)
            (scratch / f'{code}.rpc.txt').write_text(raw, encoding='utf-8')
            status['capture_mode'] = 'public ujx1Bf RPC'
        body, title, citations, urls = extract(raw)
        status.update({'status': 'captured', 'shareTitle': title, 'body_chars': len(body),
                       'citation_count': len(citations), 'url_count': len(urls),
                       'output': out.relative_to(HERE).as_posix()})
        head = '<!-- Capture metadata\n' + json.dumps(status, ensure_ascii=False, indent=2) + '\n-->\n\n'
        tail = '\n\n<!-- End of verbatim report body -->\n\n## Captured citation map\n\n'
        for number, sources in sorted(citations.items()):
            for url, label in sorted(sources):
                tail += f'- [cite: {number}] {label}: <{url}>\n'
        tail += '\n## URLs in the public share data\n\n' + '\n'.join(f'- <{u}>' for u in urls) + '\n'
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('w', encoding='utf-8', newline='') as handle:
            handle.write(head + body + tail)
        print(json.dumps(status, ensure_ascii=True))
        return 0
    except Exception as error:
        status['error'] = f'{type(error).__name__}: {error}'
        print(json.dumps(status, ensure_ascii=True))
        return 1
    finally:
        status_path.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    raise SystemExit(main())

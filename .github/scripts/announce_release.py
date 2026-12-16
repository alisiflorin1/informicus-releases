#!/usr/bin/env python3
"""Tell installed Informicus browsers that a new version exists.

Informicus does not look at the release list. It reads one small file, informicus-latest.json
(a gist), and offers an update when the version in it is newer than its own. This script writes
that file from a published release, so the step can no longer be forgotten.

Environment:
  TAG         release tag, e.g. v0.5.1 (anything else, such as android-v0.3.1, is ignored)
  REPO        owner/name of the releases repository
  GIST_ID     id of the gist that holds informicus-latest.json
  GH_TOKEN    token used to read the release (the workflow's own token)
  GIST_TOKEN  token allowed to write gists (repository secret); not needed with DRY_RUN=1
  DRY_RUN     1 = print the file instead of writing it
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

API = 'https://api.github.com'
GIST_FILE = 'informicus-latest.json'
NOTES_MAX = 600  # the update window shows at most this many characters
ASSET_WAIT_S = 600  # a release may be published a moment before its last file is uploaded


def call(method, url, token=None, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header('Accept', 'application/vnd.github+json')
    req.add_header('X-GitHub-Api-Version', '2022-11-28')
    req.add_header('User-Agent', 'informicus-release-announce')
    if token:
        req.add_header('Authorization', 'Bearer ' + token)
    if body is not None:
        req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def notice(msg):
    print('::notice::' + msg)


def fail(msg):
    print('::error::' + msg)
    sys.exit(1)


def vtuple(v):
    return tuple(int(x) for x in v.split('.'))


def required_assets(v):
    return [
        f'Informicus-Setup-{v}.exe',
        f'Informicus-{v}-win.zip',
        f'Informicus-{v}-mac-arm64.pkg',
        f'Informicus-{v}-mac-x64.pkg',
        'SHA256SUMS-Windows.txt',
        'SHA256SUMS-macOS.txt',
    ]


def first_sentence(text):
    text = re.sub(r'\*\*|`', '', text).strip()
    m = re.search(r'[.!?](?=\s|$)', text)
    # a full stop inside brackets, e.g. "(from 0.4.1)", is not the end of the sentence
    while m and text[:m.end()].count('(') > text[:m.end()].count(')'):
        m = re.compile(r'[.!?](?=\s|$)').search(text, m.end())
    out = text[:m.end()] if m else text
    return out if out[-1:] in '.!?' else out + '.'


def notes_from(body, version):
    """Short summary: the first sentence of every bullet under the bold headings (Fixes, New, …)."""
    lines = body.replace('\r\n', '\n').split('\n')
    if '---' in [l.strip() for l in lines]:  # the download table comes first, the notes after the rule
        lines = lines[[l.strip() for l in lines].index('---') + 1:]
    sections, current = [], None
    for line in lines:
        s = line.strip()
        head = re.fullmatch(r'\*\*([^*]+)\*\*:?', s)
        if head:
            current = [head.group(1).strip().rstrip(':'), []]
            sections.append(current)
        elif s.startswith(('- ', '* ')) and current:
            current[1].append(first_sentence(s[2:]))
        elif s and not line.startswith((' ', '\t')):
            current = None  # a plain paragraph ends the list
    out = ''
    for title, items in sections:
        if not items:
            continue
        part = f'{title}: ' + ' '.join(items)
        if len(out) + len(part) + 1 > NOTES_MAX:
            for n in range(len(items) - 1, 0, -1):  # keep as many whole bullets as fit
                part = f'{title}: ' + ' '.join(items[:n]) + ' …'
                if len(out) + len(part) + 1 <= NOTES_MAX:
                    break
            else:
                break
        out = (out + ' ' + part).strip()
    return out or f'Informicus {version} is available. See the release page for what is new.'


def main():
    tag = os.environ.get('TAG', '').strip()
    repo = os.environ['REPO']
    gist_id = os.environ['GIST_ID']
    gh_token = os.environ.get('GH_TOKEN') or None
    gist_token = os.environ.get('GIST_TOKEN') or None
    dry = os.environ.get('DRY_RUN') == '1'

    m = re.fullmatch(r'v(\d+\.\d+\.\d+)', tag)
    if not m:
        notice(f'"{tag}" is not a desktop release (vX.Y.Z); nothing to announce.')
        return
    version = m.group(1)

    if not dry and not gist_token:
        fail('The repository secret GIST_TOKEN is missing (a token allowed to write gists). '
             f'Informicus {version} was NOT announced to installed browsers.')

    want = required_assets(version)
    deadline = time.time() + (0 if dry else ASSET_WAIT_S)
    while True:
        try:
            rel = call('GET', f'{API}/repos/{repo}/releases/tags/{tag}', gh_token)
        except urllib.error.HTTPError as e:
            fail(f'Release {tag} not found in {repo} (HTTP {e.code}).')
        if rel.get('draft') or rel.get('prerelease'):
            notice(f'{tag} is a draft or a pre-release; nothing to announce.')
            return
        have = {a['name'] for a in rel.get('assets', []) if a.get('state') == 'uploaded'}
        missing = [f for f in want if f not in have]
        if not missing or time.time() >= deadline:
            break
        print('Waiting for files: ' + ', '.join(missing))
        time.sleep(30)
    if missing:
        fail(f'Release {tag} lacks: {", ".join(missing)}. Informicus {version} was NOT announced: '
             'the update button would download a file that does not exist. Add the files, then run this workflow by hand.')

    # the workflow's own token may not read gists at all (403), so a dry run without the secret
    # reads the public copy instead (it can lag a few minutes behind)
    try:
        if gist_token:
            now = json.loads(call('GET', f'{API}/gists/{gist_id}', gist_token)['files'][GIST_FILE]['content'])
        else:
            owner = repo.split('/')[0]
            now = call('GET', f'https://gist.githubusercontent.com/{owner}/{gist_id}/raw/{GIST_FILE}')
        current = str(now.get('version', ''))
    except urllib.error.HTTPError as e:
        fail(f'Could not read the gist (HTTP {e.code}). The GIST_TOKEN secret is probably expired or lacks '
             f'the "Gists: read and write" permission. Informicus {version} was NOT announced.')
    except (KeyError, ValueError):
        current = ''
    if re.fullmatch(r'\d+\.\d+\.\d+', current) and vtuple(version) <= vtuple(current):
        notice(f'Installed browsers already know about {current}; {version} is not newer. Nothing changed.')
        return

    info = {'version': version, 'url': rel['html_url'], 'notes': notes_from(rel.get('body') or '', version)}
    content = json.dumps(info, indent=2, ensure_ascii=False) + '\n'
    print(content)
    if dry:
        notice(f'Dry run: {current or "(nothing)"} -> {version}, the gist was not changed.')
        return

    try:
        call('PATCH', f'{API}/gists/{gist_id}', gist_token, {'files': {GIST_FILE: {'content': content}}})
    except urllib.error.HTTPError as e:
        fail(f'Could not write the gist (HTTP {e.code}). The GIST_TOKEN secret is probably expired or lacks '
             f'the "Gists: read and write" permission. Informicus {version} was NOT announced.')
    after = json.loads(call('GET', f'{API}/gists/{gist_id}', gist_token)['files'][GIST_FILE]['content'])
    if after.get('version') != version:
        fail(f'The gist still says {after.get("version")} after the update.')
    notice(f'Installed browsers will now be offered Informicus {version} (was {current or "nothing"}).')


if __name__ == '__main__':
    main()

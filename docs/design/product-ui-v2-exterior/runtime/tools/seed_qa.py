"""Seed the isolated QA store: generate 3 candidates for the CES program and apply one (Rev 2), like the production project."""
import json, sys, urllib.request
BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8792'
def req(path, body=None, token=None):
    h = {'Accept': 'application/json'}
    if token: h['X-Exhibit-Workspace'] = token
    if body is not None: h['Content-Type'] = 'application/json'
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body, ensure_ascii=False).encode(), headers=h)
    with urllib.request.urlopen(r, timeout=300) as resp: return json.load(resp)
ws = req('/api/general/workspace')
print('project', ws['project']['title'], 'program', ws['program'].get('project_id'), 'zones', len(ws['program']['zones']), 'assets', len(ws['program']['assets']))
plan = req('/api/general/generate', {'program': ws['program'], 'count': 3, 'resolution': .5}, ws['workspace_token'])
print('generated', plan['valid_count'], '/', plan['requested_count'], [c['id'] for c in plan['candidates']], [c['errors'] for c in plan['candidates']])
cur = req('/api/general/workspace')
acc = req('/api/general/apply', {'candidate_id': cur['selected'], 'source_revision': cur['source_revision'], 'reason': 'EXO-EXT-D3 isolated QA: apply first candidate as unapproved concept'}, cur['workspace_token'])
print('applied', acc['accepted'], 'approved', acc['approved'], 'valid', acc['report']['valid'])
cur = req('/api/general/workspace')
saved = req('/api/general/workspace/save', {'draft': {'stage': 'dashboard'}, 'expected_version': cur['workspace_version']}, cur['workspace_token'])
print('saved rev', saved['source_revision'], 'selected', saved['selected'], 'cands', len(saved['plan']['candidates']))

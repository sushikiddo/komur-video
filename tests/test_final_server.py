"""Real localhost HTTP coverage for final studio data and download boundaries.

Provider network/browser calls are forbidden by default. OAuth's one successful
callback substitutes only the token endpoint; the server and Pipeline stay real.
"""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import threading
import time
import urllib.parse
import zipfile

import pytest

from test_app_pipeline import pipeline_env
from test_studio_pipeline import prepare
from app.pipeline import Pipeline
from app.server import make_server
import delivery
import youtube_analytics


@pytest.fixture
def served_final(pipeline_env, monkeypatch):
    prepare(pipeline_env)
    (pipeline_env / 'out').mkdir()
    (pipeline_env / '.env').write_text('PRIVATE_FIXTURE=never-serve-this\n', encoding='utf-8')
    monkeypatch.delenv('ELEVENLABS_API_KEY', raising=False)
    monkeypatch.setattr(youtube_analytics, '_request_json',
                        lambda *a, **k: pytest.fail('External provider network is forbidden'))
    monkeypatch.setattr(youtube_analytics.webbrowser, 'open', lambda *a, **k: False)
    pipe = Pipeline(pipeline_env, sync=True)
    server = make_server(pipe, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield pipe, server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def request(served, path, *, method='GET', data=None, raw=None, headers=None):
    _, port = served
    supplied = dict(headers or {})
    if data is not None:
        raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
        supplied.setdefault('Content-Type', 'application/json')
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
    try:
        connection.request(method, path, body=raw, headers=supplied)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def post(served, action, data=None, **kwargs):
    return request(served, '/api/studio/' + action, method='POST', data=data or {}, **kwargs)


def decoded(result):
    code, _, raw = result
    return code, json.loads(raw)


def snapshot(served):
    code, body = decoded(request(served, '/api/status'))
    assert code == 200
    return body


def test_profile_action_persists_without_claiming_listening_and_errors_are_http_errors(served_final):
    code, result = decoded(post(served_final, 'profile', {'voice_notes': 'Sakin ve meraklı.', 'listened': False}))
    assert code == 200 and result['ok']
    profile = snapshot(served_final)['studio']['profile']
    assert profile['voice_notes'] == 'Sakin ve meraklı.' and profile['listened'] is False
    assert decoded(post(served_final, 'profile', {'listened': 'yes'}))[0] == 400
    assert decoded(post(served_final, 'profile', {'favourite': {'request_key': 'a'*64, 'id': 'b'*32}}))[0] == 400
    assert decoded(post(served_final, 'unknown-action'))[0] == 400
    assert snapshot(served_final)['studio']['profile'] == profile


def test_studio_busy_conflict_and_idle_job_actions_do_not_start_work(served_final, monkeypatch):
    pipe, _ = served_final
    monkeypatch.setattr(pipe, 'start_render', lambda: pytest.fail('Idle resume must not render'))
    assert decoded(post(served_final, 'resume'))[0] == 400
    assert decoded(post(served_final, 'cancel'))[0] == 400
    pipe.lock.acquire()
    try:
        code, body = decoded(post(served_final, 'profile', {'voice_notes': 'Blocked'}))
        assert code == 409 and body['message'] == 'meşgul'
        code, _, _ = request(served_final, '/api/backup-import', method='POST', raw=b'zip',
                             headers={'Content-Type': 'application/octet-stream'})
        assert code == 409
    finally:
        pipe.lock.release()
    assert snapshot(served_final)['studio']['job']['state'] == 'idle'


def test_csv_route_uses_dates_mapping_and_deduplicates_real_records(served_final):
    data = {'start': '2026-11-01', 'end': '2026-11-07', 'mapping': {'abcdefghijk': '99-sinir'},
            'text': 'Video ID,Views,Average view duration\nabcdefghijk,25,00:00:12\n'}
    first = decoded(post(served_final, 'analytics-import', data))
    assert first[0] == 200 and first[1]['ok']
    records = snapshot(served_final)['engagement']['records']
    assert len(records) == 1 and records[0]['views'] == 25 and records[0]['avg_watch_seconds'] == 12
    assert decoded(post(served_final, 'analytics-import', data))[0] == 200
    assert snapshot(served_final)['engagement']['records'] == records
    invalid = dict(data, text='Video ID,Views\nabcdefghijk,not-a-number\n')
    assert decoded(post(served_final, 'analytics-import', invalid))[0] == 400
    assert snapshot(served_final)['engagement']['records'] == records


def test_quota_without_key_remains_unknown_and_preflight_has_actual_checks(served_final):
    code, data = decoded(post(served_final, 'quota'))
    assert code == 200 and data['quota']['state'] == 'unknown' and data['quota']['remaining'] is None
    code, data = decoded(post(served_final, 'preflight'))
    assert code == 200 and data['checks']
    assert any(row['id'] == 'ffmpeg' for row in data['checks'])


def test_oauth_callback_uses_dynamic_loopback_pkce_and_never_returns_credentials(served_final, monkeypatch):
    pipe, port = served_final
    client = {'installed': {'client_id': 'fixture.apps.googleusercontent.com', 'client_secret': 'testdummy'}}
    assert decoded(post(served_final, 'youtube-config', {'client': client}))[0] == 200
    code, auth = decoded(post(served_final, 'youtube-auth'))
    assert code == 200
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(auth['auth_url']).query)
    redirect = f'http://127.0.0.1:{port}/oauth/youtube/callback'
    assert query['redirect_uri'] == [redirect] and query['code_challenge_method'] == ['S256']
    calls = []
    def token_request(url, data=None, token=None):
        calls.append((url, data))
        assert data['redirect_uri'] == redirect and data['code_verifier']
        return {'access_token': 'test-token', 'refresh_token': 'dummy-token', 'expires_in': 3600}
    monkeypatch.setattr(youtube_analytics, '_request_json', token_request)
    callback = '/oauth/youtube/callback?' + urllib.parse.urlencode({'state': query['state'][0], 'code': 'one-use-code'})
    code, result = decoded(request(served_final, callback))
    assert code == 200 and result['ok'] and len(calls) == 1
    public = json.dumps(snapshot(served_final)) + json.dumps(result)
    assert all(secret not in public for secret in ('testdummy', 'test-token', 'dummy-token', 'one-use-code'))
    assert snapshot(served_final)['studio']['youtube']['connected'] is True
    assert decoded(request(served_final, callback))[0] == 400 and len(calls) == 1
    assert pipe.root.joinpath('.studio/connections').is_dir()


@pytest.mark.parametrize('query', ['state=wrong&code=unused', 'state=a&state=b&code=unused', 'error=access_denied'])
def test_oauth_invalid_callback_never_reaches_provider(served_final, query):
    code, data = decoded(request(served_final, '/oauth/youtube/callback?' + query))
    assert code == 400 and data['ok'] is False
    assert snapshot(served_final)['studio']['youtube']['connected'] is False


def test_backup_http_download_upload_restore_roundtrip_and_keeps_local_secret(served_final):
    pipe, _ = served_final
    assert decoded(post(served_final, 'profile', {'voice_notes': 'Portable guide'}))[0] == 200
    code, result = decoded(post(served_final, 'backup'))
    assert code == 200 and result['ok']
    code, headers, archive = request(served_final, result['url'])
    assert code == 200 and headers['Content-Type'] == 'application/zip'
    assert headers['Cache-Control'] == 'no-store'
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        assert 'project/.studio/channel.json' in package.namelist()
        assert not any('.env' in name or '/connections/' in name for name in package.namelist())
    code, _, partial = request(served_final, result['url'], headers={'Range': 'bytes=0-15'})
    assert code == 206 and partial == archive[:16]
    code, _, raw = request(served_final, '/api/backup-import?name=portable.zip', method='POST', raw=archive,
                           headers={'Content-Type': 'application/octet-stream'})
    staged = json.loads(raw)
    assert code == 200 and staged['ok'] and staged['files'] > 0
    assert decoded(post(served_final, 'profile', {'voice_notes': 'After backup'}))[0] == 200
    assert decoded(post(served_final, 'restore-backup', {'id': staged['id']}))[0] == 200
    assert snapshot(served_final)['studio']['profile']['voice_notes'] == 'Portable guide'
    assert pipe.root.joinpath('.env').read_text(encoding='utf-8') == 'PRIVATE_FIXTURE=never-serve-this\n'


@pytest.mark.parametrize('headers,body,expected', [
    ({'Content-Type': 'application/json'}, b'{}', 415),
    ({'Content-Type': 'application/octet-stream', 'Content-Length': '0'}, b'', 413),
    ({'Content-Type': 'application/octet-stream', 'Content-Length': str(200*1024*1024+1)}, b'', 413),
    ({'Content-Type': 'application/octet-stream'}, b'not-a-zip', 400),
])
def test_backup_import_enforces_transport_limits_before_restore(served_final, headers, body, expected):
    before = snapshot(served_final)['draft_revision']
    code, _, _ = request(served_final, '/api/backup-import', method='POST', raw=body, headers=headers)
    assert code == expected
    assert snapshot(served_final)['draft_revision'] == before


def test_hostile_zip_path_rejected_over_http_without_replacing_data(served_final):
    pipe, _ = served_final
    malicious = b'overwrite-secret'
    name = 'project/../.env'
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr(name, malicious)
        archive.writestr('manifest.json', json.dumps({'format': 'komur-project', 'version': 1,
            'files': {name: {'sha256': hashlib.sha256(malicious).hexdigest(), 'size': len(malicious)}}}))
    code, _, _ = request(served_final, '/api/backup-import', method='POST', raw=stream.getvalue(),
                         headers={'Content-Type': 'application/octet-stream'})
    assert code == 400
    assert pipe.root.joinpath('.env').read_text().startswith('PRIVATE_FIXTURE=')
    assert not list(pipe.root.glob('.studio/imports/*/project.zip'))


def register_output(served):
    pipe, _ = served
    video = pipe.out_dir() / 'sample.mp4'
    video.write_bytes(bytes(range(256))*4)  # transport fixture, never a claim of valid MP4 QC
    captions = pipe.out_dir() / 'sample.vtt'
    captions.write_bytes(b'WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nMerhaba\n')
    return delivery.register(pipe.root, pipe.out_dir(), {'slug': '99-sinir'},
                             {'video': video, 'vtt': captions}, {'errors': [], 'warnings': []})


def test_studio_file_serves_registered_bytes_ranges_and_caption_mime(served_final):
    output = register_output(served_final)
    code, headers, raw = request(served_final, output['video_url'], headers={'Range': 'bytes=10-19'})
    assert code == 206 and raw == bytes(range(10, 20))
    assert headers['Content-Range'] == 'bytes 10-19/1024' and headers['Content-Type'] == 'video/mp4'
    code, headers, raw = request(served_final, output['vtt_url'])
    assert code == 200 and headers['Content-Type'].startswith('text/vtt') and raw.startswith(b'WEBVTT')
    assert decoded(post(served_final, 'approve-output', {'id': output['id'], 'sha256': output['sha256'],
                                                       'viewed': True, 'listened': False}))[0] == 400
    assert decoded(post(served_final, 'approve-output', {'id': output['id'], 'sha256': '0'*64,
                                                       'viewed': True, 'listened': True}))[0] == 400
    assert snapshot(served_final)['studio']['outputs'][0]['approved'] is False


@pytest.mark.parametrize('suffix', ['../.env', '..%2F.env', '..%5C.env', '%252e%252e%252f.env',
                                     '.env', 'unregistered.mp4', 'sample.mp4/extra'])
def test_studio_file_rejects_traversal_and_unregistered_names(served_final, suffix):
    output = register_output(served_final)
    code, _, raw = request(served_final, f'/studio-file/{output["id"]}/{suffix}')
    assert code == 404 and b'never-serve-this' not in raw


def test_studio_file_rejects_even_registered_path_outside_output_root(served_final):
    output = register_output(served_final)
    pipe, _ = served_final
    manifest = pipe.root / '.studio/deliveries' / (output['id']+'.json')
    data = json.loads(manifest.read_text(encoding='utf-8'))
    data['files']['sample.mp4']['path'] = str(pipe.root / '.env')
    manifest.write_text(json.dumps(data), encoding='utf-8')
    code, _, raw = request(served_final, output['video_url'])
    assert code == 404 and b'never-serve-this' not in raw


@pytest.mark.parametrize('path', ['/backup/..%2F.env', '/backup/..%5C.env', '/backup/'+'a'*32+'.zip',
                                  '/backup/'+'A'*32+'.zip', '/studio-file/'+'a'*32+'/.env'])
def test_unknown_ids_and_backup_traversal_are_not_downloads(served_final, path):
    assert request(served_final, path)[0] == 404


@pytest.mark.parametrize('target', ['profile', 'backup'])
def test_foreign_origin_rejected_before_mutating_studio(served_final, target):
    before = snapshot(served_final)['studio']['profile']
    assert post(served_final, target, {'voice_notes': 'attacker'},
                headers={'Origin': 'https://attacker.invalid'})[0] == 403
    assert snapshot(served_final)['studio']['profile'] == before
    assert not list(served_final[0].root.glob('.studio/backups/*/project.zip'))


@pytest.mark.parametrize('method,path,headers,raw', [
    ('POST', '/api/backup-import', {'Origin': 'https://attacker.invalid', 'Content-Type': 'application/octet-stream'}, b'zip'),
    ('POST', '/api/studio/profile', {'Host': 'attacker.invalid', 'Content-Type': 'application/json'}, b'{}'),
    ('GET', '/oauth/youtube/callback?state=x&code=x', {'Host': 'attacker.invalid'}, None),
    ('GET', '/backup/'+'a'*32+'.zip', {'Host': 'attacker.invalid'}, None),
    ('GET', '/studio-file/'+'a'*32+'/sample.mp4', {'Host': 'attacker.invalid'}, None),
])
def test_host_and_origin_gate_all_new_route_families(served_final, method, path, headers, raw):
    code, _, body = request(served_final, path, method=method, headers=headers, raw=raw)
    assert code == 403 and b'never-serve-this' not in body


@pytest.mark.parametrize('headers,raw,expected', [
    ({'Content-Type': 'text/plain'}, b'{}', 415),
    ({'Content-Type': 'application/json'}, b'[]', 400),
    ({'Content-Type': 'application/json'}, b'{broken', 400),
])
def test_studio_actions_require_json_objects(served_final, headers, raw, expected):
    assert request(served_final, '/api/studio/profile', method='POST', headers=headers, raw=raw)[0] == expected


class DelayedBodyConnection(http.client.HTTPConnection):
    """Put the body in a later packet, after the server has parsed headers."""
    def send(self, data):
        if data == b'{}':
            time.sleep(.01)
        return super().send(data)


@pytest.mark.parametrize('path,headers,expected', [
    ('/api/backup-import', {'Content-Type': 'application/json'}, 415),
    ('/api/studio/profile', {'Content-Type': 'text/plain'}, 415),
    ('/api/studio/profile', {'Content-Type': 'application/json', 'Origin': 'https://attacker.invalid'}, 403),
    ('/api/studio/profile', {'Content-Type': 'application/json', 'Host': 'attacker.invalid'}, 403),
])
def test_early_rejection_delivers_complete_response_with_delayed_small_body(served_final, path, headers, expected):
    _, port = served_final
    before = snapshot(served_final)['studio']['profile']
    for _ in range(8):
        connection = DelayedBodyConnection('127.0.0.1', port, timeout=3)
        try:
            connection.request('POST', path, body=b'{}', headers=headers)
            response = connection.getresponse()
            body = response.read()
            assert response.status == expected
            assert len(body) == int(response.getheader('Content-Length'))
        finally:
            connection.close()
    assert snapshot(served_final)['studio']['profile'] == before


def test_incomplete_rejected_small_body_has_one_bounded_deadline(served_final):
    _, port = served_final
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=1.5)
    try:
        started = time.monotonic()
        connection.request('POST', '/api/backup-import', body=b'{', headers={
            'Content-Type': 'application/json', 'Content-Length': '2'})
        response = connection.getresponse()
        assert response.status == 415 and json.loads(response.read())['ok'] is False
        assert time.monotonic() - started < 1.5
    finally:
        connection.close()
    assert snapshot(served_final)['studio']['job']['state'] == 'idle'


@pytest.mark.parametrize('length,content_type,expected', [
    ('65537', 'application/json', 415),
    (str(201*1024*1024), 'application/octet-stream', 413),
    ('not-a-length', 'application/json', 415),
])
def test_early_rejection_never_reads_large_or_invalid_declared_bodies(served_final, monkeypatch, length, content_type, expected):
    # An accidental attempt to read would exceed this deadline. The response must
    # arrive while the socket still has a deliberately unavailable request body.
    from app import server
    monkeypatch.setattr(server, 'REJECT_BODY_TIMEOUT', 2.0, raising=False)
    _, port = served_final
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=1.0)
    try:
        connection.request('POST', '/api/backup-import', body=b'', headers={
            'Content-Type': content_type, 'Content-Length': length})
        response = connection.getresponse()
        assert response.status == expected
        assert json.loads(response.read())['ok'] is False
    finally:
        connection.close()

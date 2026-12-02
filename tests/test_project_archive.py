"""Portable real project data, hostile ZIP boundaries and transactional recovery."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import stat
import sys
import zipfile

import pytest

import build
import draft_store
import voice_cache


def archive_module():
    try:
        import project_archive
    except ModuleNotFoundError:
        pytest.fail('Portable project archive module is missing')
    return project_archive


def put(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    return path


def packed(files, *, hashes=True, bad_hash=False, symlink=None):
    stream = io.BytesIO()
    manifest = {'format': 'komur-project', 'version': 1, 'files': {}}
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            if symlink == name:
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                z.writestr(info, data)
            else:
                z.writestr(name, data)
            if hashes:
                manifest['files'][name] = {'sha256': '0'*64 if bad_hash else hashlib.sha256(data).hexdigest(), 'size': len(data)}
        z.writestr('manifest.json', json.dumps(manifest))
    return stream.getvalue()


def fixture_project(root):
    cfg = {'title':'Kömür', 'slug':'01-komur', 'voice':'alp', 'engine':'elevenlabs',
           'scenes':[{'id':'s1','say':'Bir kömür tanesi.', 'text':'Bir kömür tanesi.', 'media':'assets/support/image.png'}]}
    draft = root/'app/draft/scenes.json'
    draft_store.save(draft, cfg)
    previous = dict(cfg, title='Önceki', scenes=[{'id':'s1','say':'Önceki kayıt.', 'text':'Önceki kayıt.', 'media':'assets/support/clip.mp4'}])
    draft_store.save(draft, previous)
    draft_store.save(draft, cfg)
    put(root, 'assets/support/image.png', b'real image bytes')
    put(root, 'assets/support/image.png.json', '{"license":"CC0","source":"local"}')
    put(root, 'assets/support/clip.mp4', b'referenced historical video')
    put(root, 'assets/music/rain.wav', b'local ambience')
    put(root, 'assets/music/CREDITS.md', 'Recorded locally')
    for data in (cfg, previous):
        key = voice_cache.request_key(build.voice_request(data))
        for name, content in [('raw.mp3', b'whole take'), ('words.json', b'[]'), ('take.json', b'{"label":"Alp"}')]:
            put(root, f'.voice-cache/{key}/{"a"*32}/{name}', content)
    put(root, '.voice-cache/'+'b'*64+'/'+'c'*32+'/raw.mp3', b'unrelated')
    put(root, '.studio/channel.json', '{"name":"Kömür"}')
    put(root, '.studio/episodes.json', '[]')
    put(root, '.engagement/metrics.json', '{"records":[]}')
    put(root, 'build.py', 'print("portable source")')
    for name in ['.env', '.env.production', '.git/config', '.studio/connections/tokens.json', '.studio/jobs/live.json', 'tmp/live.lock', 'private.pem']:
        put(root, name, 'secret or transient')
    return draft


def test_roundtrip_media_history_relevant_voice_channel_metrics_and_secrets(tmp_path):
    api = archive_module()
    root, target, out = tmp_path/'origin', tmp_path/'target', tmp_path/'output'
    draft = fixture_project(root)
    result = api.create(root, out, draft)
    assert len(result['id']) == 32 and result['path'] == api.backup_file(root, result['id'])
    with zipfile.ZipFile(result['path']) as z:
        names = z.namelist()
        assert 'source/build.py' in names
        assert not any('secret' in name or '.env' in name or 'connections/' in name or 'jobs/' in name or '.git/' in name for name in names)
        assert not any('b'*64 in name for name in names)
    put(target, '.env', 'keep my credentials')
    put(target, 'build.py', 'running code')
    incoming = api.stage(target, result['path'].read_bytes())
    restored = api.restore(target, out, incoming['id'])
    assert restored['ok'], restored
    assert json.loads((target/'app/draft/scenes.json').read_text(encoding='utf-8'))['title'] == 'Kömür'
    assert len(draft_store.versions(target/'app/draft/scenes.json')) == 2
    for name in ['assets/support/image.png', 'assets/support/image.png.json', 'assets/support/clip.mp4', 'assets/music/rain.wav', 'assets/music/CREDITS.md', '.studio/channel.json', '.studio/episodes.json', '.engagement/metrics.json']:
        assert (target/name).read_bytes() == (root/name).read_bytes()
    assert sorted(p.relative_to(target).as_posix() for p in (target/'.voice-cache').rglob('raw.mp3')) == sorted(p.relative_to(root).as_posix() for p in (root/'.voice-cache').rglob('raw.mp3') if 'b'*64 not in str(p))
    assert (target/'.env').read_text() == 'keep my credentials'
    assert (target/'build.py').read_text() == 'running code'


@pytest.mark.parametrize('name', ['../escaped', '/absolute', 'C:/drive', 'project/assets/../bad.png', 'project/assets/CON.png', 'project/assets/file.png.', 'project/assets/a:stream', 'project/assets/a\\b.png'])
def test_stage_rejects_unsafe_zip_paths_without_writes(tmp_path, name):
    api = archive_module()
    with pytest.raises(ValueError):
        api.stage(tmp_path, packed({name:b'bad'}))
    assert not (tmp_path/'.studio/imports').exists()


@pytest.mark.parametrize('files', [
    {'project/assets/support/bad*.png':b'bad'},
    {'project/assets/support/First/a.png':b'a', 'project/assets/support/first/b.png':b'b'},
    {'project/.studio/channel.json':b'['*2000+b']'*2000},
])
def test_stage_rejects_windows_wildcards_directory_aliases_and_deep_json(tmp_path, files):
    api = archive_module()
    with pytest.raises(ValueError):
        api.stage(tmp_path, packed(files))


@pytest.mark.parametrize('kwargs', [{'hashes':False}, {'bad_hash':True}, {'symlink':'project/assets/support/link.png'}])
def test_stage_rejects_missing_corrupt_hashes_and_symlinks(tmp_path, kwargs):
    api = archive_module()
    with pytest.raises(ValueError):
        api.stage(tmp_path, packed({'project/assets/support/link.png':b'target'}, **kwargs))


def test_stage_rejects_case_duplicates_unknown_data_and_bomb(tmp_path, monkeypatch):
    api = archive_module()
    for files in [{'project/assets/A.png':b'a','project/assets/a.png':b'b'}, {'project/.studio/connections/tokens.json':b'{}'}, {'project/app/server.py':b'evil'}]:
        with pytest.raises(ValueError):
            api.stage(tmp_path, packed(files))
    monkeypatch.setattr(api, 'MAX_TOTAL_BYTES', 10)
    with pytest.raises(ValueError):
        api.stage(tmp_path, packed({'project/assets/support/image.png':b'a'*50}))


def test_restore_revalidates_staged_bytes_and_rolls_back_all_replacements(tmp_path, monkeypatch):
    api = archive_module()
    root, out = tmp_path/'root', tmp_path/'out'
    old = put(root, 'app/draft/scenes.json', '{"old":true}')
    channel = put(root, '.studio/channel.json', '{"old":true}')
    incoming = api.stage(root, packed({'project/app/draft/scenes.json':b'{"new":true}', 'project/.studio/channel.json':b'{"new":true}'}))
    original_replace = api.os.replace
    count = 0
    def fail_second(source, destination):
        nonlocal count
        if Path(destination) in (old, channel):
            count += 1
            if count == 2:
                raise OSError('injected disk failure')
        return original_replace(source, destination)
    monkeypatch.setattr(api.os, 'replace', fail_second)
    result = api.restore(root, out, incoming['id'])
    assert not result['ok'] and result.get('backup_id')
    assert old.read_bytes() == channel.read_bytes() == b'{"old":true}'
    monkeypatch.setattr(api.os, 'replace', original_replace)
    (root/'.studio/imports'/incoming['id']/'project.zip').write_bytes(b'broken')
    assert not api.restore(root, out, incoming['id'])['ok']
    assert old.read_bytes() == b'{"old":true}'


def test_verified_configured_output_roundtrip_rewrites_paths_and_keeps_approval(tmp_path):
    api = archive_module()
    root, target, old_out, new_out = [tmp_path/name for name in ('root','target','outside-original-output','new-output')]
    fixture_project(root)
    video = put(old_out, '01-komur.mp4', b'verified final video')
    ident = 'd'*32
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    manifest = {'id':ident, 'files':{video.name:{'path':str(video.resolve()),'sha256':digest}}, 'roles':{'video':video.name}, 'sha256':digest, 'approved':True,'listened':True,'viewed':True,'ok':True,'report':{'errors':[]}}
    put(root, f'.studio/deliveries/{ident}.json', json.dumps(manifest))
    backup = api.create(root, old_out)
    incoming = api.stage(target, backup['path'].read_bytes())
    result = api.restore(target, new_out, incoming['id'])
    assert result['ok'], result
    data = json.loads((target/f'.studio/deliveries/{ident}.json').read_text())
    new_video = Path(data['files'][video.name]['path'])
    assert new_video.is_relative_to(new_out.resolve()) and new_video.read_bytes() == video.read_bytes()
    assert data['approved'] and data['sha256'] == digest
    assert new_video != video


def test_restore_rejects_existing_destination_symlink(tmp_path):
    api = archive_module()
    root, elsewhere = tmp_path/'root', tmp_path/'elsewhere'
    elsewhere.mkdir()
    (root/'assets').mkdir(parents=True)
    try:
        (root/'assets/support').symlink_to(elsewhere, target_is_directory=True)
    except OSError:
        pytest.skip('symlink privilege unavailable')
    incoming = api.stage(root, packed({'project/assets/support/image.png':b'image'}))
    result = api.restore(root, tmp_path/'out', incoming['id'])
    assert not result['ok'] and not (elsewhere/'image.png').exists()


def test_restore_accepts_own_backup_and_small_repetitive_data(tmp_path):
    api = archive_module()
    original = '{"description":"'+'a'*30000+'"}'
    path = put(tmp_path, '.studio/channel.json', original)
    backup = api.create(tmp_path, tmp_path/'out')
    path.write_text('{"changed":true}')
    result = api.restore(tmp_path, tmp_path/'out', backup['id'])
    assert result['ok'], result
    assert path.read_text() == original


def test_create_checks_every_selected_file_for_linked_ancestors(tmp_path, monkeypatch):
    api = archive_module()
    fixture_project(tmp_path)
    original_linked = api._linked
    monkeypatch.setattr(api, '_linked', lambda path: Path(path) == tmp_path/'.voice-cache' or original_linked(path))
    with pytest.raises(ValueError):
        api.create(tmp_path, tmp_path/'out')


@pytest.mark.parametrize('mode', ['ratio', 'count', 'member', 'invalid-json', 'duplicate', 'missing-manifest'])
def test_stage_enforces_complete_zip_bounds(tmp_path, monkeypatch, mode):
    api = archive_module()
    files = {'project/assets/support/image.png':b'png'}
    if mode == 'ratio':
        files = {'project/assets/support/image.png':b'0'*40000}
    if mode == 'count':
        monkeypatch.setattr(api, 'MAX_MEMBERS', 1)
    if mode == 'member':
        monkeypatch.setattr(api, 'MAX_MEMBER_BYTES', 2)
    if mode == 'invalid-json':
        files = {'project/.studio/channel.json':b'invalid-json'}
    raw = packed(files)
    if mode in ('duplicate', 'missing-manifest'):
        stream = io.BytesIO(raw if mode == 'duplicate' else b'')
        with zipfile.ZipFile(stream, 'a' if mode == 'duplicate' else 'w') as z:
            z.writestr('project/assets/support/image.png', b'other')
        raw = stream.getvalue()
    with pytest.raises(ValueError):
        api.stage(tmp_path, raw)


def test_create_enforces_total_before_reading_remaining_files(tmp_path, monkeypatch):
    api = archive_module()
    put(tmp_path, 'scenes.json', '{"data":"'+'a'*100+'"}')
    put(tmp_path, 'build.py', 'source')
    monkeypatch.setattr(api, 'MAX_TOTAL_BYTES', 20)
    with pytest.raises(ValueError):
        api.create(tmp_path, tmp_path/'out')
    assert not (tmp_path/'.studio/backups').exists()


def test_portable_source_includes_runtime_tools_prompts_and_only_safe_config(tmp_path):
    api = archive_module()
    root, target, out = [tmp_path/name for name in ('root', 'target', 'out')]
    runtime = {
        'tools/music_fetch.mjs':'export const music = true;',
        'tools/bg_fetch.mjs':'export const background = true;',
        'tools/fetch_fonts.py':'print("fonts")',
        'app/prompts/writer.txt':'Write the film.',
        'app/prompts/auditor.txt':'Audit the film.',
        'app/prompts/repair.txt':'Repair the film.',
    }
    for name, content in runtime.items():
        put(root, name, content)
    safe_config = {'writer_model':'gemini-4-hydrogen-medium',
                   'auditor_model':'gemini-4-neon-medium', 'timeout':600}
    put(root, 'app/config.json', json.dumps({**safe_config, 'api_key':'testdummy',
                                          'client_secret':'dummy-token'}))
    put(root, 'app/prompts/private.txt', 'not a runtime prompt')
    put(root, 'tools/credentials.json', '{"token":"private"}')
    put(root, 'tools/helper.txt', 'not a runtime source')
    backup = api.create(root, out)
    with zipfile.ZipFile(backup['path']) as archive:
        names = archive.namelist()
        for name, content in runtime.items():
            assert archive.read('source/'+name).decode() == content
        assert json.loads(archive.read('source/app/config.json')) == safe_config
        assert not any(name.startswith('project/tools/') for name in names)
        assert 'source/app/prompts/private.txt' not in names
        assert 'source/tools/credentials.json' not in names
        assert 'source/tools/helper.txt' not in names
        assert b'testdummy' not in b''.join(archive.read(name) for name in names)
    running = {name:'running installation' for name in runtime}
    running['app/config.json'] = json.dumps({'writer_model':'gemini-current', 'timeout':300})
    for name, content in running.items():
        put(target, name, content)
    incoming = api.stage(target, backup['path'].read_bytes())
    result = api.restore(target, out, incoming['id'])
    assert result['ok'], result
    for name, content in running.items():
        assert (target/name).read_text() == content


@pytest.mark.parametrize('config', [
    {'writer_model':'gemini-valid\nsecret'}, {'auditor_model':{'secret':'value'}},
    {'timeout':True}, {'timeout':0}, {'timeout':3601},
])
def test_source_config_rejects_malformed_runtime_settings(tmp_path, config):
    api = archive_module()
    put(tmp_path, 'app/config.json', json.dumps(config))
    with pytest.raises(ValueError):
        api.create(tmp_path, tmp_path/'out')


def test_source_config_import_cannot_expand_safe_setting_allowlist(tmp_path):
    api = archive_module()
    with pytest.raises(ValueError):
        api.stage(tmp_path, packed({'source/app/config.json':b'{"api_key":"private"}'}))


def test_actual_runtime_source_archive_imports_without_installed_project_or_secrets(tmp_path):
    api = archive_module()
    repository = Path(__file__).resolve().parents[1]
    root, extracted, out = [tmp_path/name for name in ('source-project', 'extracted', 'out')]
    # Copy real runtime source into a bounded project fixture, without media/cache
    # or credentials. Selection is independent of the archive's source allowlist.
    selected = list(repository.glob('*.py')) + [repository/'Video Yap.bat']
    for directory, extensions in [('app', {'.py', '.txt', '.json'}),
                                  ('worlds', {'.py'}), ('tools', {'.py', '.mjs'}),
                                  ('windows', {'.ps1', '.bat'})]:
        for path in (repository/directory).rglob('*'):
            if path.is_file() and path.suffix in extensions and not any(
                    part in {'draft', '__pycache__'} for part in path.relative_to(repository).parts):
                selected.append(path)
    for path in selected:
        put(root, path.relative_to(repository).as_posix(), path.read_bytes())
    expected_config = json.loads((repository/'app/config.json').read_text(encoding='utf-8'))
    put(root, '.env', 'do-not-export')
    put(root, '.studio/connections/youtube.json',  '{"token":"fake-token"}')
    archive_result = api.create(root, out)
    with zipfile.ZipFile(archive_result['path']) as archive:
        names = archive.namelist()
        assert 'source/worlds/__init__.py' in names
        assert 'source/Video Yap.bat' in names
        assert 'source/windows/kurulum.ps1' in names
        for name in names:
            assert 'do-not-export' not in archive.read(name).decode('utf-8', errors='ignore')
            if name.startswith('source/'):
                put(extracted, name.removeprefix('source/'), archive.read(name))
    script = '''
import compileall, json, pathlib, sys
root = pathlib.Path.cwd()
sys.path.insert(0, str(root))
assert compileall.compile_dir(root, quiet=1)
import build, worlds, app.server, app.pipeline
for module in (build, worlds, app.server, app.pipeline):
    assert pathlib.Path(module.__file__).resolve().is_relative_to(root)
config = json.loads((root/'app/config.json').read_text(encoding='utf-8'))
assert set(config) <= {'writer_model', 'auditor_model', 'timeout'}
assert not (root/'.env').exists()
assert not (root/'.studio/connections').exists()
print(json.dumps(config, sort_keys=True))
'''
    result = subprocess.run([sys.executable, '-I', '-c', script], cwd=extracted,
                            text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {key:expected_config[key] for key in
                                         ('writer_model', 'auditor_model', 'timeout') if key in expected_config}

"""Bounded portable archives; uploaded source is never installed or executed.

The caller holds the application's job lock during create/stage/restore. Each
archive is a ZIP with manifest.json and SHA256-bound project/source/output data.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import time
import uuid
import zipfile
import zlib
import output_layout

MAX_ARCHIVE_BYTES = 200 * 1024 * 1024
MAX_MEMBER_BYTES = 200 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
MAX_MEMBERS = 5000
MAX_RATIO = 250
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MEDIA = {'.png', '.jpg', '.jpeg', '.webp', '.mp4', '.webm', '.mov', '.mp3', '.wav', '.m4a'}
OUTPUT = MEDIA | {'.zip', '.srt', '.vtt', '.txt', '.json'}
HEX32 = r'[a-f0-9]{32}'
HEX64 = r'[a-f0-9]{64}'
RESERVED = re.compile(r'(?i)^(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)')


def _name(value):
    if not isinstance(value, str) or not value or len(value) > 240:
        raise ValueError('Yedekte geçersiz dosya adı.')
    if any(c in value for c in '\\:%<>"|?*') or any(ord(c) < 32 for c in value):
        raise ValueError('Yedekte güvenli olmayan dosya yolu.')
    parts = value.split('/')
    if any(not p or p in ('.', '..') or p.endswith((' ', '.')) or RESERVED.match(p) for p in parts):
        raise ValueError('Yedekte güvenli olmayan dosya yolu.')
    return PurePosixPath(value)


def _secret(path):
    parts = PurePosixPath(path).parts
    return any(p.lower().startswith('.env') or p.lower() in {
        '.git', '.aws', '.ssh', '.secrets', 'node_modules', '__pycache__', '.pytest_cache',
        'credentials', 'credentials.json', 'secrets.json', 'tokens.json',
        'client_secret.json', 'token.json', 'id_rsa', 'id_ed25519',
    } or Path(p).suffix.lower() in {'.pem', '.key', '.p12', '.pfx'} for p in parts)


def _data_path(relative):
    """This allowlist is code, never an uploaded manifest instruction."""
    if _secret(relative):
        return False
    if relative in {'scenes.json', 'app/draft/scenes.json', 'app/draft/idea.txt',
                    'app/draft/task.md', 'app/draft/audit.json', '.studio/channel.json',
                    '.studio/episodes.json', '.studio/ideas.json', '.engagement/metrics.json'}:
        return True
    if re.fullmatch(r'app/draft/versions/'+HEX64+r'(?:\.meta)?\.json', relative):
        return True
    if re.fullmatch(r'\.voice-cache/'+HEX64+'/'+HEX32+r'/(?:raw\.mp3|words\.json|take\.json)', relative):
        return True
    if re.fullmatch(r'\.studio/deliveries/'+HEX32+r'\.json', relative):
        return True
    p = PurePosixPath(relative)
    if len(p.parts) >= 2 and p.parts[0] == 'assets':
        # Source code, HTML/SVG and executable assets are not runtime imports.
        return (p.suffix.lower() in MEDIA or
                p.name.lower() in {'credits.md', 'license.md', 'license.txt', 'sources.json'} or
                p.suffix.lower() == '.json' and Path(p.stem).suffix.lower() in MEDIA)
    return False


def _source_path(relative):
    if _secret(relative):
        return False
    p = PurePosixPath(relative)
    if len(p.parts) == 1:
        return p.suffix.lower() in {'.py', '.html', '.css', '.js', '.md'} or p.name in {
            'package.json', 'package-lock.json', 'requirements.txt', 'LICENSE', 'meta.json', 'Video Yap.bat'}
    if relative in {'app/config.json', 'app/prompts/writer.txt',
                    'app/prompts/auditor.txt', 'app/prompts/repair.txt',
                    'app/prompts/ideas.txt', 'app/prompts/assistant.txt',
                    'app/prompts/seylori-yazar.txt'}:
        return True
    if p.parts[0] == 'seylori':
        return (len(p.parts) == 2 and p.suffix == '.py' or
                len(p.parts) == 3 and p.parts[1] == 'fonts' and p.suffix in {'.ttf', '.txt'})
    if p.parts[0] == 'tools':
        return p.suffix.lower() in {'.py', '.mjs'}
    if p.parts[0] == 'worlds':
        return p.suffix.lower() == '.py'
    if p.parts[0] == 'windows':
        return p.suffix.lower() in {'.ps1', '.bat'}
    if p.parts[0] in {'app', 'docs', 'tests', 'scripts', 'compositions'}:
        if len(p.parts) > 1 and p.parts[1] in {'draft', 'tmp', 'out'}:
            return False
        return p.suffix.lower() in {'.py', '.html', '.css', '.js', '.md', '.ps1', '.sh'}
    return p.parts[:2] in {('assets', 'fonts'), ('assets', 'vendor')} and p.suffix.lower() in {'.woff', '.woff2', '.js', '.md', '.txt'}


def _member_path(name):
    p = _name(name)
    if _secret(name):
        raise ValueError('Özel dosyalar yedeğe alınamaz.')
    if p.parts[0] == 'project' and _data_path('/'.join(p.parts[1:])):
        return
    if p.parts[0] == 'source' and _source_path('/'.join(p.parts[1:])):
        return
    if (len(p.parts) == 3 and p.parts[0] == 'outputs' and
            re.fullmatch(HEX32, p.parts[1]) and p.suffix.lower() in OUTPUT):
        return
    raise ValueError('Yedekte izin verilmeyen dosya var.')


def _linked(path):
    try:
        info = path.lstat()
        return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))
    except FileNotFoundError:
        return False


def _safe(base, relative):
    """Reject symlinks, Windows junctions and collisions along the entire path."""
    relative = str(_name(relative))
    base = Path(base).absolute()
    for part in [base, *base.parents]:
        if _linked(part):
            raise ValueError('Yedek yolu sembolik bağlantı veya junction içeremez.')
    target = base
    for component in PurePosixPath(relative).parts:
        if target.exists() and not target.is_dir():
            raise ValueError('Yedek yolu bir dosyayla çakışıyor.')
        if target.is_dir():
            # Reject Windows-equivalent collisions even when restoring on POSIX.
            for existing in target.iterdir():
                if existing.name.casefold() == component.casefold() and existing.name != component:
                    raise ValueError('Dosya adı büyük/küçük harf çakışması.')
        target = target / component
        if _linked(target):
            raise ValueError('Yedek yolu sembolik bağlantı veya junction içeremez.')
    if target.exists() and not target.is_file():
        raise ValueError('Hedef dosya yerine klasör var.')
    if not target.resolve().is_relative_to(base.resolve()):
        raise ValueError('Yedek yolu proje dışına çıkamaz.')
    return target


def _json(data):
    if len(data) > 10 * 1024 * 1024:
        raise ValueError('Yedekteki JSON verisi fazla büyük.')
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Yinelenen JSON anahtarı.')
            result[key] = value
        return result
    try:
        result = json.loads(data.decode('utf-8'), object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError('Yedekteki JSON fazla iç içe.') from exc
    pending = [(result, 0)]
    while pending:
        value, depth = pending.pop()
        if depth > 64:
            raise ValueError('Yedekteki JSON fazla iç içe.')
        if isinstance(value, dict):
            pending.extend((v, depth+1) for v in value.values() if isinstance(v, (dict, list)))
        elif isinstance(value, list):
            pending.extend((v, depth+1) for v in value if isinstance(v, (dict, list)))
    return result


def _encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode('utf-8')


def _source_config(raw):
    """Export runtime settings, never arbitrary connection or secret fields."""
    data = _json(raw)
    if not isinstance(data, dict):
        raise ValueError('Kaynak uygulama ayarları bir nesne olmalı.')
    clean = {key:data[key] for key in ('writer_model', 'auditor_model', 'timeout') if key in data}
    for key in ('writer_model', 'auditor_model'):
        if key in clean and (not isinstance(clean[key], str) or
                             not re.fullmatch(r'gemini-[A-Za-z0-9][A-Za-z0-9._-]{0,119}', clean[key])):
            raise ValueError('Kaynak yedeğinde geçersiz Gemini model ayarı.')
    if 'timeout' in clean and (type(clean['timeout']) is not int or not 1 <= clean['timeout'] <= 3600):
        raise ValueError('Kaynak yedeğinde timeout 1–3600 saniye olmalı.')
    return clean


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _validated(raw):
    """Validate all entries and hashes in memory before creating a staged folder."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_ARCHIVE_BYTES:
        raise ValueError('Yedek ZIP dosyası en fazla 200 MB olabilir.')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            if not 1 <= len(members) <= MAX_MEMBERS:
                raise ValueError('Yedekte fazla dosya var.')
            names, aliases, total = {}, {}, 0
            for info in members:
                _name(info.filename)
                parts = PurePosixPath(info.filename).parts
                for length in range(1, len(parts)+1):
                    prefix = '/'.join(parts[:length])
                    if aliases.setdefault(prefix.casefold(), prefix) != prefix:
                        raise ValueError('Yedekte klasör adı büyük/küçük harf çakışması.')
                if info.orig_filename != info.filename or info.is_dir() or info.flag_bits & 1:
                    raise ValueError('Şifreli, boş adlı veya klasör ZIP girdisi desteklenmiyor.')
                if info.filename.casefold() in names:
                    raise ValueError('Yedekte yinelenen dosya adı.')
                mode = info.external_attr >> 16
                kind = stat.S_IFMT(mode)
                if kind not in (0, stat.S_IFREG):
                    raise ValueError('Yedekte bağlantı veya özel dosya var.')
                if info.file_size > MAX_MEMBER_BYTES or info.file_size > max(1, info.compress_size) * MAX_RATIO:
                    raise ValueError('Yedek dosyasının açılmış boyutu güvenli sınırı aşıyor.')
                total += info.file_size
                if total > MAX_TOTAL_BYTES:
                    raise ValueError('Yedeğin toplam açılmış boyutu sınırı aşıyor.')
                names[info.filename.casefold()] = info.filename
            # A file may never also be the parent directory of another member.
            for name in names.values():
                if any(str(p).casefold() in names for p in PurePosixPath(name).parents if str(p) != '.'):
                    raise ValueError('Yedekte dosya/klasör çakışması.')
            info = archive.getinfo('manifest.json')
            if info.file_size > MAX_MANIFEST_BYTES:
                raise ValueError('Yedek manifesti fazla büyük.')
            manifest = _json(archive.read(info))
            if not isinstance(manifest, dict) or manifest.get('format') != 'komur-project' or manifest.get('version') != 1:
                raise ValueError('Desteklenmeyen proje yedeği.')
            records = manifest.get('files')
            if not isinstance(records, dict) or set(records) != set(names.values()) - {'manifest.json'}:
                raise ValueError('Yedek dosya listesi veya hash kaydı eksik.')
            contents = {}
            for name, record in records.items():
                _member_path(name)
                if not isinstance(record, dict) or not isinstance(record.get('sha256'), str) or not re.fullmatch(HEX64, record['sha256']):
                    raise ValueError('Yedek hash kaydı eksik veya geçersiz.')
                info = archive.getinfo(name)
                if type(record.get('size')) is not int or record['size'] != info.file_size:
                    raise ValueError('Yedek boyut kaydı eşleşmiyor.')
                data = archive.read(info)
                if len(data) != record['size'] or _digest(data) != record['sha256']:
                    raise ValueError('Yedek dosyasının SHA256 doğrulaması başarısız.')
                if name.startswith('project/') and name.endswith('.json'):
                    if not isinstance(_json(data), (dict, list)):
                        raise ValueError('Yedekte geçersiz JSON verisi.')
                if name == 'source/app/config.json' and _json(data) != _source_config(data):
                    raise ValueError('Kaynak uygulama ayarları yalnız güvenli çalışma alanlarını içerebilir.')
                if name == 'project/.studio/ideas.json':
                    from app.ideas import validate_store
                    validate_store(_json(data))
                contents[name] = data
            _delivery_records(contents)
            return contents
    except (OSError, KeyError, TypeError, AttributeError, UnicodeError, zipfile.BadZipFile, NotImplementedError, RuntimeError) as exc:
        raise ValueError('Yedek ZIP dosyası bozuk veya güvenli değil.') from exc


def _delivery_records(contents):
    """A delivery is accepted only with a complete, hashed output set."""
    used = set()
    records = {}
    for name, raw in contents.items():
        if not name.startswith('project/.studio/deliveries/'):
            continue
        data = _json(raw)
        ident = PurePosixPath(name).stem
        if not isinstance(data, dict) or data.get('id') != ident or not isinstance(data.get('files'), dict) or not data['files']:
            raise ValueError('Çıktı manifesti bozuk.')
        for filename, item in data['files'].items():
            if str(_name(filename)) != filename or '/' in filename or Path(filename).suffix.lower() not in OUTPUT:
                raise ValueError('Çıktı dosya adı güvenli değil.')
            member = f'outputs/{ident}/{filename}'
            if not isinstance(item, dict) or member not in contents or _digest(contents[member]) != item.get('sha256'):
                raise ValueError('Çıktı dosyası eksik veya hash uyuşmuyor.')
            used.add(member)
        roles = data.get('roles')
        if not isinstance(roles, dict) or not all(isinstance(v, str) and v in data['files'] for v in roles.values()):
            raise ValueError('Çıktı rol kayıtları bozuk.')
        video = roles.get('video')
        if video not in data['files'] or data.get('sha256') != data['files'][video]['sha256']:
            raise ValueError('Ana video hash kaydı bozuk.')
        records[ident] = data
    if used != {name for name in contents if name.startswith('outputs/')}:
        raise ValueError('Manifesti olmayan çıktı dosyası.')
    return records


def _walk(folder):
    if not folder.is_dir() or _linked(folder):
        return
    for parent, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = [d for d in dirs if not _linked(Path(parent)/d) and not _secret(d) and
                   d.lower() not in {'tmp', 'temp', '.build', 'build', 'out', 'dist',
                                     '.hyperframes', '.superpowers', 'previews'}]
        for name in sorted(files):
            path = Path(parent)/name
            if not _linked(path) and path.is_file():
                yield path


def _collect(root, out, draft_path):
    contents = {}
    def add(name, path):
        _member_path(name)
        path = _safe(root, path.relative_to(root).as_posix())
        size = path.stat().st_size
        if size > MAX_MEMBER_BYTES:
            raise ValueError('Yedek için tek dosya boyutu sınırı aşıldı.')
        if (sum(len(data) for key, data in contents.items() if key != name) + size > MAX_TOTAL_BYTES or
                len(contents) + (name not in contents) >= MAX_MEMBERS):
            raise ValueError('Yedeğin toplam boyutu veya dosya sayısı sınırı aşıldı.')
        raw = path.read_bytes()
        contents[name] = _encoded(_source_config(raw)) if name == 'source/app/config.json' else raw
    # Walk only bounded known trees; never descend into caches, jobs or secrets.
    paths = [p for p in root.iterdir() if p.is_file() and not _linked(p)]
    for folder in ('app', 'docs', 'tests', 'scripts', 'tools', 'worlds', 'windows', 'compositions', 'assets', 'seylori'):
        paths.extend(_walk(root/folder))
    for path in paths:
        relative = path.relative_to(root).as_posix()
        if _source_path(relative):
            add('source/'+relative, path)
        if _data_path(relative) and not relative.startswith('.studio/deliveries/'):
            add('project/'+relative, path)
    for relative in ('.studio/channel.json', '.studio/episodes.json', '.studio/ideas.json', '.engagement/metrics.json'):
        path = _safe(root, relative)
        if path.is_file():
            add('project/'+relative, path)
    if draft_path is not None:
        draft = Path(draft_path)
        if not draft.is_absolute():
            draft = root/draft
        if draft.is_dir():
            draft = draft/'scenes.json'
        if not draft.absolute().is_relative_to(root) or _safe(root, draft.absolute().relative_to(root).as_posix()) != draft.absolute():
            raise ValueError('Taslak yedeklenen proje içinde olmalı.')
        if draft.is_file():
            add('project/app/draft/scenes.json', draft)
            for path in _walk(draft.parent/'versions'):
                relative = 'app/draft/versions/'+path.name
                if _data_path(relative):
                    add('project/'+relative, path)
    # Whole-script cache identity is exactly the production request contract.
    import build
    import voice_cache
    keys = set()
    for name, raw in list(contents.items()):
        if name in {'project/scenes.json', 'project/app/draft/scenes.json'} or (name.startswith('project/app/draft/versions/') and not name.endswith('.meta.json')):
            try:
                cfg = _json(raw)
                if isinstance(cfg, dict) and cfg.get('scenes'):
                    keys.add(voice_cache.request_key(build.voice_request(cfg)))
                    if cfg.get("engine") == "elevenlabs":
                        keys.add(voice_cache.request_key(build.legacy_voice_request(cfg)))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    for key in sorted(keys):
        for path in _walk(root/'.voice-cache'/key):
            relative = path.relative_to(root).as_posix()
            if _data_path(relative):
                add('project/'+relative, path)
    directory = root/'.studio/deliveries'
    for path in _walk(directory):
        if not re.fullmatch(HEX32+r'\.json', path.name):
            continue
        try:
            _safe(root, path.relative_to(root).as_posix())
            data = _json(path.read_bytes())
            temporary = {'project/.studio/deliveries/'+path.name: path.read_bytes()}
            for filename, item in data['files'].items():
                _name(filename)
                if '/' in filename:
                    raise ValueError('Geçersiz çıktı dosyası.')
                target = Path(item['path']).absolute()
                if not output_layout.contains(out,target):
                    raise ValueError('Çıktı yapılandırılmış klasör dışında.')
                base = out if target.is_relative_to(out) else output_layout.sources(out)
                target = _safe(base, target.relative_to(base).as_posix())
                if not target.is_file() or target.stat().st_size > MAX_MEMBER_BYTES:
                    raise ValueError('Çıktı bulunamadı veya fazla büyük.')
                temporary[f'outputs/{path.stem}/{filename}'] = target.read_bytes()
            _delivery_records(temporary)
            if sum(map(len, contents.values())) + sum(map(len, temporary.values())) > MAX_TOTAL_BYTES:
                raise ValueError('Yedeğin toplam boyutu sınırı aşıldı.')
            contents.update(temporary)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            # Missing/stale delivery records must never claim recovered approval.
            continue
    return contents


def _write_archive(contents):
    manifest = {'format':'komur-project', 'version':1, 'created':time.time(),
                'files':{name:{'sha256':_digest(data), 'size':len(data)} for name, data in contents.items()}}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(contents.items()):
            # Avoid creating a compression-ratio false positive for repetitive
            # legitimate JSON/text; stored entries remain within upload limits.
            stored = len(data) > 65536 or len(data) > max(1, len(zlib.compress(data))) * 200
            archive.writestr(name, data, compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
        archive.writestr('manifest.json', _encoded(manifest))
    raw = stream.getvalue()
    _validated(raw)
    return raw


def _store(root, category, raw):
    ident = uuid.uuid4().hex
    path = _safe(root, f'.studio/{category}/{ident}/project.zip')
    path.parent.mkdir(parents=True, exist_ok=False)
    try:
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        path.parent.rmdir()
        raise
    return ident, path


def create(root, out, draft_path=None):
    root, out = Path(root).absolute(), Path(out).absolute()
    contents = _collect(root, out, draft_path)
    raw = _write_archive(contents)
    ident, path = _store(root, 'backups', raw)
    return {'id':ident, 'path':path, 'filename':f'komur-project-{ident}.zip', 'files':len(contents)}


def stage(root, data: bytes):
    contents = _validated(data)
    ident, _ = _store(Path(root).absolute(), 'imports', data)
    return {'id':ident, 'files':len(contents), 'message':'Yedek doğrulandı; geri yüklemeye hazır.'}


def backup_file(root, ident):
    if not isinstance(ident, str) or not re.fullmatch(HEX32, ident):
        return None
    try:
        path = _safe(root, f'.studio/backups/{ident}/project.zip')
        return path if path.is_file() else None
    except (OSError, ValueError):
        return None


def restore(root, out, ident):
    backup_id = None
    installed, prepared = [], []
    root, out = Path(root).absolute(), Path(out).absolute()
    transaction = None
    try:
        if not isinstance(ident, str) or not re.fullmatch(HEX32, ident):
            raise ValueError('Geçersiz yedek kimliği.')
        path = _safe(root, f'.studio/imports/{ident}/project.zip')
        if not path.is_file():
            path = _safe(root, f'.studio/backups/{ident}/project.zip')
        if not path.is_file() or path.stat().st_size > MAX_ARCHIVE_BYTES:
            raise ValueError('Doğrulanmış yedek bulunamadı.')
        contents = _validated(path.read_bytes())
        deliveries = _delivery_records(contents)
        replacements = {}
        for name, data in contents.items():
            if name.startswith('project/'):
                relative = name[len('project/'):]
                replacements[_safe(root, relative)] = data
        for delivery_id, data in deliveries.items():
            for filename, item in data['files'].items():
                base = output_layout.destination(out,filename).parent
                target = _safe(base, f'restored-{ident}/{delivery_id}/{filename}')
                replacements[target] = contents[f'outputs/{delivery_id}/{filename}']
                item['path'] = str(target)
            # Approval is a hash-bound recorded user action, never inferred.
            approved = (data.get('approved') is True and data.get('listened') is True and data.get('viewed') is True and
                        isinstance(data.get('report'), dict) and not data['report'].get('errors'))
            data.update(approved=approved, listened=approved, viewed=approved)
            replacements[_safe(root, f'.studio/deliveries/{delivery_id}.json')] = _encoded(data)
        # Snapshot before any destination changes; secrets remain in place.
        backup_id = create(root, out)['id']
        transaction = _safe(root, f'.studio/imports/{ident}/transaction-{uuid.uuid4().hex}/marker').parent
        transaction.mkdir(parents=True, exist_ok=False)
        for index, (target, data) in enumerate(replacements.items()):
            previous = None
            if target.exists():
                previous = transaction/f'old-{index}'
                shutil.copy2(target, previous)
            target.parent.mkdir(parents=True, exist_ok=True)
            pending = target.with_name(f'.{target.name}.{uuid.uuid4().hex}.part')
            prepared.append((target, pending, previous))
            with pending.open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        for target, pending, previous in prepared:
            os.replace(pending, target)
            installed.append((target, previous))
        return {'ok':True, 'files':len(replacements), 'message':'Proje geri yüklendi; önceki durum ayrıca yedeklendi.', 'backup_id':backup_id}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        rollback_failed = False
        for target, previous in reversed(installed):
            try:
                if previous:
                    shutil.copy2(previous, target)
                else:
                    target.unlink(missing_ok=True)
            except OSError:
                rollback_failed = True
        result = {'ok':False, 'files':0, 'message':('Geri yükleme tamamlanamadı. Kurtarma yedeğini kullanın.' if rollback_failed else 'Yedek geri yüklenemedi; önceki proje verileri korundu.')}
        if backup_id:
            result['backup_id'] = backup_id
        if rollback_failed:
            result['recovery_required'] = True
        return result
    finally:
        for _, pending, _ in prepared:
            pending.unlink(missing_ok=True)
        # Exact owned transaction folder only; keep recovery data if rollback failed.
        if transaction is not None and not locals().get('rollback_failed', False):
            for file in transaction.iterdir():
                file.unlink()
            transaction.rmdir()

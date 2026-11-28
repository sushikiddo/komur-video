"""Keep final videos/covers separate from supporting delivery files."""
from pathlib import Path

SOURCE_FOLDER = 'Kömür Kaynak Video Bilgileri'
VIDEOS = {'.mp4', '.webm', '.mov', '.mkv', '.avi', '.m4v'}
IMAGES = {'.png', '.jpg', '.jpeg', '.webp'}


def is_final(name):
    path = Path(name)
    return path.suffix.lower() in VIDEOS or (
        path.suffix.lower() in IMAGES and path.stem.lower().endswith('-kapak'))


def sources(out):
    path = Path(out).resolve().parent / SOURCE_FOLDER
    if path.is_symlink() or getattr(path,'is_junction',lambda:False)():
        raise ValueError('Kaynak çıktı klasörü bağlantı olamaz.')
    return path


def destination(out, name):
    if not isinstance(name, str) or Path(name).name != name or any(c in name for c in ('/', '\\', ':', '..')):
        raise ValueError('Geçersiz çıktı dosyası adı.')
    return (Path(out).resolve() if is_final(name) else sources(out)) / name


def contains(out, path):
    """Legacy files inside out remain valid; only support files use the sibling."""
    path = Path(path).resolve()
    return path.is_relative_to(Path(out).resolve()) or (
        not is_final(path.name) and path.is_relative_to(sources(out)))

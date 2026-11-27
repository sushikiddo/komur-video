from pathlib import Path
import worlds


def test_every_registered_world_ships_a_webp_preview():
    folder=Path(__file__).resolve().parent.parent/'app/static/worlds'
    assert {p.stem for p in folder.glob('*.webp')}==set(worlds.WORLDS)
    for world in worlds.WORLDS:
        content=(folder/f'{world}.webp').read_bytes()
        assert content[:4]==b'RIFF' and content[8:12]==b'WEBP'

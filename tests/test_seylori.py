"""Gerçek üretim, harici bağlantı ve kredi kullanmadan Seylori akışını sınar."""
from __future__ import annotations

from http.client import HTTPConnection
from io import BytesIO
import json

import output_layout
from pathlib import Path
import threading

import pytest

from app import procs, server
from app.pipeline import Pipeline
from app.seylori_flow import SeyloriFlow
from seylori import STIL_GORSEL, ses, uretim, yazar

PILOT = Path(__file__).resolve().parents[1] / "examples/seylori/18-ayrilik"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def story():
    return read(PILOT / "hikaye.json")


def test_render_timing(story):
    pytest.importorskip("PIL")
    from seylori.render import FIRST_SHOT, LOOP_SHOT, chunks, line_starts, sentence_starts, shot_times

    words = read(PILOT / "ses.json")
    text_lines = [line for line in story["metin"].splitlines() if line.strip()]
    # Planların "cumle" numarası satırdır: alıntı satırı iki cümle olduğu halde tek satır sayılır.
    lines = line_starts(story["metin"], words)
    sentences = sentence_starts(words)
    assert len(lines) == len(text_lines) and lines[0] == 0
    assert set(lines) < set(sentences) and len(sentences) == len(lines) + 1
    assert line_starts("Bir iki.", words) is None
    groups = chunks(words)
    assert [i for group in groups for i in group] == list(range(len(words)))
    assert all(1 <= len(group) <= 2 and not set(sentences).intersection(group[1:]) for group in groups)
    total = words[-1]["e"] + 2.2
    plans = story["planlar"]
    times = shot_times(plans, words, total, lines)
    assert len(times) == len(plans) + 1 and times[0] == 0 and times[-1] == total
    assert all(b - a >= 0.6 - 1e-9 for a, b in zip(times, times[1:]))
    assert times[1] >= FIRST_SHOT
    # Döngü planı son satırı bölmez; videonun son anında, başlıkla birlikte gelir.
    assert times[-2] == pytest.approx(max(total - LOOP_SHOT, words[-1]["e"] + .2, times[-3] + .6))
    for i, plan in enumerate(plans[:-1]):
        if i and not plan.get("parca"):
            first_word = words[lines[plan["cumle"] - 1]]["s"]
            floor = FIRST_SHOT if i == 1 else 0.0
            assert times[i] == pytest.approx(max(first_word - .1, times[i - 1] + .6, floor))
    # Satır içi kesmeler noktalamaya oturur: alıntı "…söndürür," / "büyükleri büyütür." / "Tıpkı…" diye bölünür.
    starts_of = {w["w"]: w["s"] for w in words}
    by_id = dict(zip((p["id"] for p in plans), times))
    quote = [p["id"] for p in plans if p["cumle"] == next(n for n, l in enumerate(text_lines, 1) if l.startswith('"'))]
    assert len(quote) == 3
    assert by_id[quote[1]] == pytest.approx(starts_of["büyükleri"] - .1)
    assert by_id[quote[2]] == pytest.approx(starts_of["Tıpkı"] - .1)


def test_valid_story(story):
    assert yazar.dogrula(story) == []


@pytest.mark.parametrize("field,value,expected", [
    ("metin", "Bir.", "70–92"), ("metin", "bir " * 75, "9–15"),
    ("metin", '"Alıntı."\n“İkinci.”', "alıntı"), ("metin", "Söz.", "alıntı"),
    ("baslik", "bir iki üç dört beş altı yedi", "Başlık"),
    ("baslik_alti_cizili", "görünmüyor", "başlıkta"),
    ("slug", "../diger", "kebab-case"), ("slug", "Bir--İki", "kebab-case"),
    ("stil", {"gorsel": "   "}, "stil.gorsel"), ("stil", None, "stil.karakterler"),
    ("planlar", [], "14–19"),
])
def test_invalid_story(story, field, value, expected):
    story[field] = value
    assert expected in " ".join(yazar.dogrula(story))


@pytest.mark.parametrize("index,field,value,expected", [
    (0, "id", "02", "id"), (1, "cumle", 0, "cümle"), (2, "cumle", 12, "cümle"),
    (3, "cumle", True, "cümle"), (0, "tekrar", "01", "İlk plan"),
    (-1, "tekrar", "02", "Son plan"), (3, "tekrar", "../../a", "tekrar"),
    (1, "efekt", ["toz", "isık"], "efekt"), (2, "efekt", ["toz", "isik", "buhar"], "efekt"),
    (1, "cumle", 1, "ilk satırda yalnız ilk plan"),
])
def test_invalid_plan(story, index, field, value, expected):
    story["planlar"][index][field] = value
    assert expected in " ".join(yazar.dogrula(story))


@pytest.mark.parametrize("repaired", [True, False])
def test_writer_repairs_once(tmp_path, story, monkeypatch, repaired):
    tasks = []

    def gemini(prompt, model, timeout, working_root):
        assert "result.json" in prompt and model == "gemini-4-neon-high"
        tasks.append((working_root / "task.md").read_text(encoding="utf-8"))
        result = story if repaired and len(tasks) == 2 else dict(story, slug="../a")
        (working_root / "result.json").write_text(json.dumps(result), encoding="utf-8")
        return 0, ""

    monkeypatch.setattr(procs, "run_gemini", gemini)
    if repaired:
        assert yazar.yaz("", tmp_path, ["Önceki konu"]) == story
    else:
        with pytest.raises(yazar.DogrulamaHatasi, match="kebab-case"):
            yazar.yaz("", tmp_path, ["Önceki konu"])
    assert len(tasks) == 2 and "slug küçük" in tasks[1]
    assert all(text in tasks[0] for text in ("konuyu sen seç", "Önceki konu", STIL_GORSEL))


def test_writer_keeps_the_fixed_visual_style(tmp_path, story, monkeypatch):
    drifted = json.loads(json.dumps(story))
    drifted["stil"]["gorsel"] = "Glossy anime illustration with dramatic golden light."

    def gemini(prompt, model, timeout, working_root):
        (working_root / "result.json").write_text(json.dumps(drifted), encoding="utf-8")
        return 0, ""

    monkeypatch.setattr(procs, "run_gemini", gemini)
    assert yazar.yaz("", tmp_path, [])["stil"]["gorsel"] == STIL_GORSEL


@pytest.fixture
def flow(tmp_path, monkeypatch, story):
    monkeypatch.setattr(procs, "DRAFT", tmp_path / "app/draft")
    monkeypatch.setenv("KOMUR_OUT", str(tmp_path / "teslim"))
    pipe = Pipeline(tmp_path, sync=True)
    calls = []

    def write(idea, folder, topics):
        calls.append(("writing", idea, topics))
        return dict(story)

    def visuals(folder, motion, *, cancel):
        calls.append(("visuals", motion))
        (folder / "gorsel").mkdir(exist_ok=True)
        for p in story["planlar"]:
            (folder / "gorsel" / (p["id"] + ".png")).write_bytes(b"png")
        return "hareket: duran görsel + efekt"

    def deliver(folder, out):
        calls.append(("deliver", out))
        out.mkdir(exist_ok=True)
        video = out / "31-ayrilik.mp4"
        video.write_bytes(b"mp4")
        return {"video": str(video)}

    monkeypatch.setattr(uretim, "yaz", write)
    monkeypatch.setattr(uretim, "gorseller", visuals)
    monkeypatch.setattr(uretim, "ses", lambda folder: calls.append(("voice",)))
    monkeypatch.setattr(uretim, "render", lambda folder: calls.append(("render",)))
    monkeypatch.setattr(uretim, "teslim", deliver)
    return pipe.seylori, calls


def test_happy_path_and_history(flow, story):
    f, calls = flow
    f.root.mkdir(parents=True)
    past = [{"baslik": str(i), "dusunur": "Ad"} for i in range(11)]
    history = f.root / "gecmis.json"
    history.write_text(json.dumps(past), encoding="utf-8")
    assert f.start("", True)["ok"]
    s = f.snapshot()
    assert s["state"] == "awaiting_voice" and not f.pipe.lock.locked()
    assert s["characters"] == len(ses.spoken(story["metin"]))
    assert all(s[k] == story[k] for k in ("baslik", "kaynak", "metin"))
    assert len(s["gorseller"]) == len(story["planlar"]) and "duran görsel" in s["message"]
    assert calls == [("writing", "", [{"baslik": str(i), "dusunur": "Ad"} for i in range(1, 11)]),
                     ("visuals", True)]
    assert not f.start("Yeni")["ok"]
    f = SeyloriFlow(f.pipe)
    assert f.snapshot() == s
    assert f.approve_voice(s["characters"])["ok"]
    result = f.snapshot()
    assert result["state"] == "done" and result["video"] in result["message"]
    assert result["video_url"] == "/video/31-ayrilik.mp4"
    assert len(result["muzik_onerileri"]) == 3 and all(m["ad"] and m["sanatci"] for m in result["muzik_onerileri"])
    assert calls[2:] == [("voice",), ("render",), ("deliver", f.pipe.out_dir())]
    assert len(read(history)) == 10 and read(history)[-1]["dusunur"] == "François de La Rochefoucauld"
    assert not f.approve_voice(None)["ok"]
    assert f.start("Başka")["ok"] and f.snapshot()["slug"] != s["slug"]


def test_blocked_retry(flow, monkeypatch):
    f, calls = flow
    with monkeypatch.context() as m:
        def bad(*args):
            raise yazar.DogrulamaHatasi(["İlk plan tekrar olamaz."])
        m.setattr(uretim, "yaz", bad)
        f.start("Bir fikir")
        assert f.snapshot()["state"] == "blocked" and "İlk plan" in f.snapshot()["message"]
        assert calls == []
    assert f.retry()["ok"] and f.snapshot()["state"] == "awaiting_voice"
    assert calls[0][1] == "Bir fikir"


def test_busy_quota_cancel_and_stale_draft(flow):
    f, calls = flow
    with f.pipe.lock:
        assert f.start("")["message"] == "meşgul"
    assert f.start("")["ok"]
    assert not f.approve_voice(1)["ok"] and f.snapshot()["state"] == "awaiting_voice"
    assert f.cancel()["ok"] and f.snapshot()["state"] == "cancelled"
    assert not f.approve_voice(None)["ok"]
    assert f.retry()["ok"] and f.snapshot()["state"] == "awaiting_voice"
    (f.root / f.snapshot()["slug"] / "hikaye.json").write_text("{}", encoding="utf-8")
    assert not f.approve_voice(None)["ok"] and f.snapshot()["state"] == "blocked"
    assert len(calls) == 2 and not f.pipe.lock.locked()


@pytest.mark.parametrize("step", ["writing", "visuals", "rendering"])
def test_midway_restart(flow, step):
    f, _ = flow
    f.root.mkdir(parents=True)
    path = f.root / "state.json"
    path.write_text(json.dumps({"state": step, "step": step}), encoding="utf-8")
    s = SeyloriFlow(f.pipe).snapshot()
    assert s["state"] == "error" and "yarıda" in s["message"] and read(path) == s


def test_cancel_during_voice_requires_new_approval(flow, monkeypatch):
    f, calls = flow
    f.start("Fikir")
    monkeypatch.setattr(uretim, "ses", lambda folder: f.cancel())
    f.approve_voice(None)
    assert f.snapshot()["state"] == "cancelled"
    before = list(calls)
    # Ses adımında durdurulan iş yeniden denenince ses onayına döner; yazım ve görseller tekrar çalışmaz.
    assert f.retry()["ok"] and f.snapshot()["state"] == "awaiting_voice"
    assert calls == before


def test_server_routes_and_files(flow, monkeypatch, tmp_path):
    f, calls = flow
    remaining = 0
    monkeypatch.setattr(server, "_read_eleven_key", lambda: None)
    monkeypatch.setattr(server.production, "quota", lambda key: {"state": "known", "remaining": remaining})
    with server.make_server(f.pipe, port=0) as srv:
        thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        thread.start()

        def request(path, body=None, **headers):
            conn = HTTPConnection("127.0.0.1", srv.server_port, timeout=3)
            try:
                headers.setdefault("Content-Type", "application/json")
                conn.request("GET" if body is None else "POST", path,
                             None if body is None else json.dumps(body), headers)
                response = conn.getresponse()
                return response.status, response.read()
            finally:
                conn.close()

        api = "/api/seylori/"
        try:
            assert json.loads(request(api + "status")[1])["state"] == "idle"
            for action in ("start", "approve-voice", "cancel", "retry"):
                assert request(api + action, {}, Origin="https://example.invalid")[0] == 403
                assert request(api + action, {}, **{"Content-Type": "text/plain"})[0] == 415
            assert request(api + "start", {"hareket": "false"})[0] == 400
            assert request(api + "start", {"idea": "", "hareket": True})[0] == 200
            s = json.loads(request(api + "status")[1])
            assert s["state"] == "awaiting_voice" and calls[-1] == ("visuals", True)
            assert request(s["gorseller"][0]) == (200, b"png")
            folder = f.root / s["slug"]
            base = f"/seylori-file/{s['slug']}/"
            (folder / "video.mp4").write_bytes(b"video")
            (folder / "kapak.jpg").write_bytes(b"jpg")
            assert request(base + "video.mp4", Range="bytes=1-3") == (206, b"ide")
            assert request(base + "kapak.jpg") == (200, b"jpg")
            outside = tmp_path / "dis.png"
            outside.write_bytes(b"private")
            (f.root / "dis.png").write_bytes(b"private")
            for suffix in ("../dis.png", "%2e%2e/dis.png", "..%2Fdis.png", "..%5Cdis.png", "%252e%252e%252fdis.png",
                           "gorsel/../kapak.jpg", "hikaye.json", "ses.mp3", "gorsel/01.png/ex"):
                assert request(base + suffix)[0] == 404
            try:
                (folder / "link.png").symlink_to(outside)
            except OSError:
                pass  # Windows'ta bağlantı oluşturma izni olmayabilir.
            else:
                assert request(base + "link.png")[0] == 404
            assert request(api + "cancel", {})[0] == request(api + "retry", {})[0] == 200
            assert request(api + "approve-voice", {})[0] == 400
            remaining = 1000
            assert request(api + "approve-voice", {})[0] == 200
            assert request(f.snapshot()["video_url"]) == (200, b"mp4")
        finally:
            srv.shutdown()
            thread.join()


def test_optional_motion_no_real_commands(tmp_path, story, monkeypatch):
    from subprocess import CompletedProcess
    from seylori import hareket

    (tmp_path / "hikaye.json").write_text(json.dumps(story), encoding="utf-8")
    (tmp_path / "gorsel").mkdir()
    calls = []
    auth = "Not signed in"
    cancel = threading.Event()

    def command(cli, folder, args, timeout):
        calls.append(args)
        if args == ["auth", "status"]:
            return CompletedProcess(args, 0, auth, "")
        assert args[:4] == ["media-use", "generate", "--type", "video"]
        assert args[-4:-2] == ["--seconds", "5"] and "--aspect" not in args
        output = folder / args[-1]
        output.write_bytes(b"clip")
        return CompletedProcess(args, int(output.name == "03.mp4"), "", "")

    monkeypatch.setattr(hareket, "_cli", lambda: ["fake"])
    monkeypatch.setattr(hareket, "_komut", command)
    fallback = "hareket: duran görsel + efekt"
    assert hareket.run(tmp_path) == fallback and not calls
    assert hareket.run(tmp_path, True) == fallback and len(calls) == 1
    auth = "Signed in"
    assert fallback in hareket.run(tmp_path, True)
    originals = sum(1 for plan in story["planlar"] if not plan.get("tekrar"))
    assert len(calls) == 2 + originals
    assert (tmp_path / "gorsel/01.mp4").is_file()
    assert not (tmp_path / "gorsel/03.mp4").exists()
    assert not (tmp_path / f"gorsel/{story['planlar'][-1]['id']}.mp4").exists()
    cancel.set()
    hareket.run(tmp_path, True, cancel=cancel)
    assert len(calls) == 2 + originals


def test_render_fallback(tmp_path, monkeypatch):
    import builtins
    from subprocess import CompletedProcess

    original = builtins.__import__

    def without_pillow(name, *args, **kwargs):
        if name == "seylori.render":
            raise ModuleNotFoundError(name="PIL")
        return original(name, *args, **kwargs)

    def run(args, **kwargs):
        assert args[-6:] == ["--with", "pillow", "python", "-m", "seylori.render", str(tmp_path.resolve())]
        return CompletedProcess(args, 0, repr({"rc": rc}), "")

    monkeypatch.setattr(builtins, "__import__", without_pillow)
    monkeypatch.setattr(uretim.subprocess, "run", run)
    monkeypatch.setattr(uretim.shutil, "which", lambda cmd: None)
    with pytest.raises(RuntimeError, match="Pillow gerekli: pip install pillow"):
        uretim.render(tmp_path)
    monkeypatch.setattr(uretim.shutil, "which", lambda cmd: "uvx")
    rc = 0
    assert uretim.render(tmp_path) == {"rc": 0}
    rc = 1
    with pytest.raises(RuntimeError, match="oluşturulamadı"):
        uretim.render(tmp_path)


def test_delivery_follows_project_numbering(tmp_path, story, monkeypatch):
    from subprocess import CompletedProcess

    monkeypatch.setattr(uretim, "ROOT", tmp_path)
    monkeypatch.setattr(uretim.subprocess, "run", lambda *a, **k: CompletedProcess([], 0, "Video 31: Önceki", ""))
    (tmp_path / "scenes.json").write_text('{"slug":"30-deneme"}', encoding="utf-8")
    (tmp_path / "hikaye.json").write_text(json.dumps(story), encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    (out / "29-eski.mp4").write_bytes(b"old")
    for name in ("video.mp4", "kapak.png", "aciklama.txt"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    result = uretim.teslim(tmp_path, out)
    assert result["slug"] == "32-ayrilik"
    assert {p.name for p in out.iterdir()} == {"29-eski.mp4", "32-ayrilik.mp4", "32-ayrilik-kapak.png"}
    # Açıklama Kömür'deki gibi kaynak klasörüne gider; paylaşım tuşları oradan okur.
    assert Path(result["aciklama"]) == output_layout.sources(out) / "32-ayrilik-aciklama.txt"
    assert Path(result["aciklama"]).read_text(encoding="utf-8") == "aciklama.txt"
    assert uretim.teslim(tmp_path, out)["slug"] == "33-ayrilik"
    assert Path(result["video"]).read_bytes() == b"video.mp4"


def test_source_backup_contains_seylori_runtime(tmp_path):
    import project_archive
    import zipfile

    root = tmp_path / "project"
    files = ["app/prompts/seylori-yazar.txt", "seylori/uretim.py",
             "seylori/fonts/Baloo2.ttf", "seylori/fonts/OFL-baloo2.txt"]
    for name in files + ["app/draft/seylori/state.json", "seylori/unknown.json"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")
    result = project_archive.create(root, tmp_path / "out")
    with zipfile.ZipFile(result["path"]) as archive:
        assert {name for name in archive.namelist() if name.startswith("source/")} == {"source/" + n for n in files}


def test_images_fall_back_to_gemini_with_the_same_card(tmp_path, monkeypatch):
    from seylori import gorsel

    calls = []

    def codex(prompt, target, refs=None):
        calls.append(("codex", refs))
        raise RuntimeError("01.png: ChatGPT görsel kotası doldu")

    def gemini(prompt, target, refs=None):
        calls.append(("gemini", refs))
        target.write_bytes(b"png")
        return target

    monkeypatch.setattr(gorsel, "_codex_image", codex)
    monkeypatch.setattr(gorsel, "_gemini_image", gemini)
    card = tmp_path / "kart.png"
    assert gorsel._image("sahne", tmp_path / "01.png", [card]) == tmp_path / "01.png"
    assert calls == [("codex", [card]), ("gemini", [card])]

    monkeypatch.setattr(gorsel, "_gemini_image", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Gemini yok")))
    with pytest.raises(RuntimeError, match="kotası doldu; Gemini yok"):
        gorsel._image("sahne", tmp_path / "02.png", [card])


def test_chatgpt_usage_limit_is_remembered(tmp_path, monkeypatch):
    from subprocess import CompletedProcess
    from seylori import gorsel

    runs = []

    def run(cmd, **kwargs):
        runs.append(cmd)
        assert "ELEVENLABS_API_KEY" not in kwargs["env"]
        return CompletedProcess(cmd, 1, "", "ERROR: You've hit your usage limit. Try again at 7:28 PM.")

    monkeypatch.setenv("ELEVENLABS_API_KEY", "gizli")
    monkeypatch.setattr(gorsel, "ROOT", tmp_path)
    monkeypatch.setattr(gorsel.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="ChatGPT görsel kotası doldu"):
        gorsel._codex_image("sahne", tmp_path / "01.png")
    assert (tmp_path / ".build/chatgpt-quota.json").is_file()
    with pytest.raises(RuntimeError, match="kotası doldu"):
        gorsel._codex_image("sahne", tmp_path / "02.png")
    assert len(runs) == 1


@pytest.mark.parametrize("inside", [True, False])
def test_gemini_accepts_only_a_new_image_in_its_session(tmp_path, monkeypatch, inside):
    from subprocess import CompletedProcess
    from seylori import gorsel

    brain = tmp_path / "brain"
    session = brain / "8f98835e-c3a8-459e-860f-c2ea6c0e50b7"
    session.mkdir(parents=True)
    outside = tmp_path / "baska.png"
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64

    def run(cmd, **kwargs):
        assert "referans1.png" in cmd[2] and (Path(kwargs["cwd"]) / "referans1.png").is_file()
        saved = session / "sahne.png" if inside else outside
        saved.write_bytes(png)
        return CompletedProcess(cmd, 0, '{"path":"%s"}' % saved, "")

    card = tmp_path / "kart.png"
    card.write_bytes(png)
    monkeypatch.setenv("AGY_BRAIN_ROOT", str(brain))
    monkeypatch.setattr(gorsel, "ROOT", tmp_path)
    monkeypatch.setattr(gorsel.shutil, "which", lambda name: "/bin/agy")
    monkeypatch.setattr(gorsel.subprocess, "run", run)
    target = tmp_path / "gorsel/03.png"
    if inside:
        assert gorsel._gemini_image("sahne", target, [card]).read_bytes() == png
    else:
        with pytest.raises(RuntimeError, match="Gemini görsel üretemedi"):
            gorsel._gemini_image("sahne", target, [card])
        assert not target.exists()


def test_captions_show_digits_not_spoken_numbers(story):
    pytest.importorskip("PIL")
    from seylori.render import display_words

    words = read(PILOT / "ses.json")
    shown = display_words(story["metin"], words)
    assert len(shown) == len(words) and all(shown)
    fake = [{"w": x} for x in "Tam iki bin yüz yıl, üç gün önce.".split()]
    assert display_words("Tam 2100 yıl, 3 gün önce.", fake) == ["Tam", "2100", "", "", "yıl,", "3", "gün", "önce."]
    assert display_words("Bir.", words) is None


def test_description_has_share_sections():
    from app.share import parse_description, split_youtube_section
    from seylori.render import post_text

    text = post_text("Hâlâ ilk ona anlatmak istersin.", "Bazıları uzaklaştıkça büyür.\n\n#ayrılık #kömür",
                     "La Rochefoucauld", "\n\nMüzik: Parça (Pixabay)")
    sections = parse_description(text)
    assert set(sections) == {"youtube", "tiktok", "instagram"}
    title, body = split_youtube_section(sections["youtube"])
    assert title == "Hâlâ ilk ona anlatmak istersin."
    assert body.endswith("#ayrılık #kömür #shorts") and "Kaynak: La Rochefoucauld" in body
    assert sections["instagram"].endswith("#ayrılık #kömür")
    assert "#keşfet" in sections["tiktok"]


def test_music_suggestions_follow_story_and_rotate(tmp_path, monkeypatch):
    from io import BytesIO
    from seylori import muzik_oneri

    ayrilik = {"baslik": "Gitmek", "metin": "Ayrılık zor. Vazgeçmek, bırakmak, gitmek. Ayrıldık."}
    first = muzik_oneri.sec(ayrilik)
    assert first[0]["id"] == "duman-kolay-degildir" and len(first) == 3
    assert first[0]["onizleme"] == "/api/seylori/music-preview/duman-kolay-degildir"
    again = muzik_oneri.sec(ayrilik, [[o["id"] for o in first]])
    assert not {o["id"] for o in first} & {o["id"] for o in again}
    assert muzik_oneri.sec({})[0]["id"] == "jakuzi-koca-bir-sacmalik"

    calls = []

    def fetch(url, timeout):
        calls.append(url)
        if "itunes.apple.com/search" in url:
            return BytesIO(json.dumps({"results": [
                {"artistName": "Duman", "previewUrl": "https://audio-ssl.itunes.apple.com/x.m4a"}]}).encode())
        return BytesIO(b"m4a")

    monkeypatch.setattr(muzik_oneri, "CACHE_DIR", tmp_path)
    assert muzik_oneri.onizleme("../etc/passwd", fetch=fetch) is None and not calls
    path = muzik_oneri.onizleme("duman-kolay-degildir", fetch=fetch)
    assert path.read_bytes() == b"m4a" and len(calls) == 2
    assert muzik_oneri.onizleme("duman-kolay-degildir", fetch=fetch) == path and len(calls) == 2

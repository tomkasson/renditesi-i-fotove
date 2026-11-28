"""Kalimi i njohjes së fytyrave nga SFace te ArcFace, pa humbur asgjë nga ç'ka bërë përdoruesi.

Gjurmët e vjetra (128) nuk krahasohen me të rejat (512), por çdo fytyrë njihet nga FOTOJA + KUTIA: detektori (YuNet)
është i njëjti, ndaj e gjen në të njëjtin vend. Hapat:
  1. Kopje rezervë e të dhënave (pa pamjet e vogla) te data/kopje_para_arcface_<data>.
  2. Rianalizim vetëm i fytyrave (kategoritë, datat, dyfishet mbeten): çdo foto me fytyra → gjurmët ArcFace.
     Mund të ndalet dhe të vazhdojë; fytyrat e vjetra mbahen te 'faces_sface' derisa mbaron gjithçka.
  3. Emrat, refuzimet ("Jo") dhe të fshehurit: nga grupet e çdo projekti të ruajtur (me emrat e vjetër), qendrat
     e reja ArcFace. Korrigjimet e fytyrave (foto + gjurmë): fytyra e njëjtë në të njëjtën foto → gjurma e re.
  4. Projektet e ruajtura: fytyrat e reja te rekordet dhe grupimi i ri.
  5. data/modeli_fytyrave.json = {"model": "arc"}: programi përdor ArcFace pas rinisjes.
Emrat që nuk dalin në asnjë projekt të ruajtur ruhen te personat_sface.json (nuk humbin, por s'njihen vetë).
"""
import datetime as dt
import json
import os
import pickle
import shutil
import threading
import time as _time

import numpy as np

import ai
import historiku
import paths

_LOADED = _time.time()

STATUS = paths.data("migrimi_arcface.json")  # gjendja/progresi (lexohet nga faqja gjatë punës)
BACKUP_SKIP = {"fotot", "fytyrat", "videot", "skanimet"}  # pamjet e vogla rikrijohen; skanimet kopjohen veç
IOU_SAME = 0.5
_thread = None


# ---------------- gjendja ----------------
# Gjendja mbahet në memorie (e lexojnë kalimi dhe dritarja e progresit, në të njëjtin proces) dhe shkruhet në disk
# rrallë, për rinisjen. Windows nuk lejon zëvendësimin e një skedari që po lexohet në atë çast (WinError 5): shkrimi
# provohet disa herë dhe, për progresin, një dështim nuk e ndal kurrë kalimin.
_lock = threading.Lock()
_mem = None
_last_write = 0.0


def _read_file():
    for _ in range(5):
        try:
            with open(STATUS, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except (PermissionError, json.JSONDecodeError):
            _time.sleep(0.1)
        except Exception:
            return {}
    return {}


def status():
    with _lock:
        if _mem is not None:
            return dict(_mem)
    return _read_file()


def _write(snap):
    os.makedirs(os.path.dirname(STATUS), exist_ok=True)
    tmp = STATUS + ".tmp"
    for _ in range(5):
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(snap, f, ensure_ascii=False, indent=1)
            os.replace(tmp, STATUS)
            return True
        except PermissionError:
            _time.sleep(0.1)
    # Zëvendësimi s'lejohet ndërsa dikush e ka hapur skedarin; shkrimi brenda tij po (leximi provon sërish kur gjen
    # një skedar gjysmë të shkruar).
    for _ in range(10):
        try:
            with open(STATUS, "w", encoding="utf-8") as f:
                json.dump(snap, f, ensure_ascii=False, indent=1)
            return True
        except PermissionError:
            _time.sleep(0.1)
    return False


def _set(**kw):
    """Përditëson gjendjen. Ndryshimet e hapit shkruhen menjëherë; progresi më së shumti çdo 2 sekonda."""
    global _mem, _last_write
    with _lock:
        if _mem is None:
            _mem = _read_file()
        _mem.update(kw, koha=dt.datetime.now().strftime("%d.%m.%Y %H:%M:%S"))
        snap = dict(_mem)
    important = bool(set(kw) - {"bere", "gjithsej", "projekte", "projekte_gjithsej", "shkarkuar"})
    if important or _time.time() - _last_write >= 2:
        if _write(snap):
            _last_write = _time.time()


def running():
    return _thread is not None and _thread.is_alive()


def stop():
    _set(ndal=True)


# ---------------- ndihmëse ----------------
def iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0.0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    return inter / (a[2] * a[3] + b[2] * b[3] - inter + 1e-9)


def match(box, faces):
    """Fytyra me kutinë më të afërt (IoU ≥ IOU_SAME) te lista, ose None."""
    best, out = IOU_SAME, None
    for f in faces or []:
        v = iou(box, f["box"])
        if v >= best:
            best, out = v, f
    return out


def _unit(v):
    v = np.asarray(v, np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


def _dedup(vs, same=0.95):
    out = []
    for v in vs:
        v = _unit(v)
        if not out or max(float(o @ v) for o in out) < same:
            out.append(v)
    return out


def backup():
    """Kopje e të dhënave (json, analiza, skanimet) para çdo ndryshimi. Kthen shtegun."""
    dst = paths.data("kopje_para_arcface_" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(dst, exist_ok=True)
    for name in os.listdir(paths.DATA):
        src = os.path.join(paths.DATA, name)
        if name.startswith("kopje") or name in BACKUP_SKIP - {"skanimet"} or name == os.path.basename(STATUS):
            continue
        if os.path.isdir(src):
            if name == "skanimet":
                shutil.copytree(src, os.path.join(dst, name))
            continue
        shutil.copy2(src, os.path.join(dst, name))
    return dst


# ---------------- 2. rianalizimi i fytyrave ----------------
def reanalyze(progress=None, should_stop=lambda: False):
    """Për çdo foto me fytyra te cache: fytyrat me ArcFace (+ cilësia). Kthen (bërë, gjithsej)."""
    from PIL import Image, ImageOps

    cache = ai.load_cache()
    todo = [k for k, c in cache.items() if c.get("faces") and ai.faces_model(c["faces"]) != "arc"]
    total = len(todo) + sum(1 for c in cache.values() if c.get("faces") and ai.faces_model(c["faces"]) == "arc")
    an = ai.Analyzer(False, True, model="arc")
    done = total - len(todo)
    for i, k in enumerate(todo):
        if should_stop():
            break
        c = cache[k]
        path = k.rsplit("|", 2)[0]
        try:
            with Image.open(path) as im:
                im.draft("RGB", (1600, 1600))
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((1600, 1600))
            new = an.faces(im)
        except Exception:
            new = []  # fotoja s'lexohet më: fytyrat e vjetra mbeten te faces_sface, të rejat bosh
        c["faces_sface"] = c["faces"]
        c["faces"] = new
        done += 1
        if progress:
            progress(done, total)
        if i % 200 == 199:
            ai.save_cache(cache)
    ai.save_cache(cache)
    return done, total


# ---------------- 3–4. emrat, korrigjimet, të fshehurit, projektet ----------------
def _new_faces_for(cache, r):
    """(fytyrat e vjetra, fytyrat e reja) të një rekordi, nga cache."""
    c = cache.get(ai._key(r)) or {}
    return c.get("faces_sface") or r.get("faces") or [], c.get("faces") if "faces_sface" in c else None


def rebuild_memory(cache):
    """Ndërton kujtesën e re (emrat, refuzimet, të fshehurit) nga projektet e ruajtura. Kthen raportin."""
    old_known = {n: np.asarray(v, np.float32) for n, v in ai.load_people().items() if v}
    old_rej = {n: np.asarray(v, np.float32) for n, v in ai.load_rejected().items() if v}
    old_hidden = ai.load_hidden()
    parts, rej, hidden = {}, {}, []
    mapped = lost = 0
    for it in historiku.items():
        try:
            _, recs, groups, _ = historiku.load(it["id"])
        except Exception:
            continue
        for g in groups or []:
            old = [np.asarray(f["emb"], np.float32) for _, f in g["faces"]]
            if not old or len(old[0]) != 128:
                continue
            cen = _unit(np.mean(old, 0))
            name = ai.name_for(cen, old_known, old_rej)
            rej_names = [n for n, vs in old_rej.items() if float(np.max(vs @ cen)) >= 0.90]
            hid = ai.is_hidden(cen, old_hidden, old_known)
            if not (name or rej_names or hid):
                continue
            new = []
            for r, f in g["faces"]:
                _, nf = _new_faces_for(cache, r)
                m = match(f["box"], nf) if nf is not None else None
                if m is not None:
                    new.append(m["emb"])
                    mapped += 1
                else:
                    lost += 1
            if not new:
                continue
            ncen = _unit(np.mean(new, 0))
            if name:
                parts.setdefault(name, []).append(ncen)
            for n in rej_names:
                rej.setdefault(n, []).append(ncen)
            if hid:
                hidden.append(ncen)
    known = {n: [[round(float(x), 5) for x in v] for v in _dedup(vs)[-ai.MAX_PARTS:]] for n, vs in parts.items()}
    missing = {n: v.tolist() for n, v in old_known.items() if n not in known}
    return {"known": known, "rejected": {n: [[round(float(x), 5) for x in v] for v in _dedup(vs)]
                                         for n, vs in rej.items()},
            "hidden": [[round(float(x), 5) for x in v] for v in _dedup(hidden)],
            "missing": missing, "fytyra_te_bartura": mapped, "fytyra_pa_cift": lost}


def convert_fixes(cache):
    """Korrigjimet (foto + gjurmë e vjetër) → gjurma e re e së njëjtës fytyrë në të njëjtën foto."""
    by_path = {}
    for k, c in cache.items():
        if "faces_sface" in c:
            by_path[os.path.normcase(k.rsplit("|", 2)[0])] = c
    out, lost = [], 0
    for e in ai.load_fixes():
        c = by_path.get(os.path.normcase(e["path"]))
        if not c:
            lost += 1
            continue
        emb = _unit(e["emb"])
        old = max(c["faces_sface"], key=lambda f: float(_unit(f["emb"]) @ emb), default=None)
        nf = match(old["box"], c["faces"]) if old is not None and float(_unit(old["emb"]) @ emb) >= 0.85 else None  # SFace
        if nf is None:
            lost += 1
            continue
        out.append(dict(e, emb=[round(float(x), 5) for x in nf["emb"]]))
    return out, lost


def convert_scans(cache, progress=None):
    """Fytyrat e reja te rekordet e çdo projekti të ruajtur dhe grupimi i ri (me pragjet dhe kujtesën ArcFace)."""
    items = historiku.items()
    for i, it in enumerate(items):
        try:
            _, recs, _, _ = historiku.load(it["id"])
        except Exception:
            continue
        for r in recs:
            c = cache.get(ai._key(r)) or {}
            if "faces_sface" in c:
                r["faces"] = c["faces"]
            elif r.get("faces") and ai.faces_model(r["faces"]) != "arc":
                r["faces"] = []  # foto pa analizë të re (e zhvendosur/fshirë): pa fytyra
        groups = ai.cluster_faces([r for r in recs if not r.get("dup_of")]) if any(r.get("faces") for r in recs) else []
        historiku.replace_groups(it["id"], recs, groups)
        try:
            historiku.set_faces(it["id"], groups)
        except Exception:
            pass
        if progress:
            progress(i + 1, len(items))


def _write_json(path, data):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def run():
    """I gjithë kalimi (thirret në një fije në sfond). Gjendja shkruhet te STATUS."""
    try:
        st = status()
        if not st.get("kopja"):
            _set(hapi="kopja", ndal=False, gabim=None)
            _set(kopja=backup())
        _set(hapi="fytyrat", ndal=False)
        done, total = reanalyze(lambda d, t: _set(bere=d, gjithsej=t), lambda: status().get("ndal"))
        if done < total:
            _set(hapi="ndalur", bere=done, gjithsej=total)
            return
        cache = ai.load_cache()
        _set(hapi="emrat")
        mem = rebuild_memory(cache)
        fixes, fixes_lost = convert_fixes(cache)
        _write_json(paths.data("personat_sface.json"), mem["missing"])  # emrat pa asnjë fytyrë të re
        _write_json(ai.PEOPLE, mem["known"])
        _write_json(ai.PEOPLE.replace(".json", "_jo.json"), mem["rejected"])
        _write_json(ai._hidden_file(), mem["hidden"])
        _write_json(ai._fixes_file(), fixes)
        _write_json(ai.MODEL_FILE, {"model": "arc", "data": dt.datetime.now().strftime("%d.%m.%Y %H:%M")})
        ai.use_model("arc")  # pragjet e ArcFace për rigrupimin e projekteve...
        try:
            _set(hapi="projektet")
            convert_scans(cache, lambda d, t: _set(projekte=d, projekte_gjithsej=t))
        finally:  # ...por ky proces (me personat e hapur me SFace) mbetet me SFace deri në rinisje
            ai.use_model("sface")
        _set(hapi="gati", raporti={"emra_para": len(mem["known"]) + len(mem["missing"]), "emra_pas": len(mem["known"]),
                                   "emra_pa_fytyra": sorted(mem["missing"]), "fytyra_te_bartura": mem["fytyra_te_bartura"],
                                   "fytyra_pa_cift": mem["fytyra_pa_cift"], "korrigjime": len(fixes),
                                   "korrigjime_pa_cift": fixes_lost, "te_fshehur": len(mem["hidden"])})
    except Exception as e:  # noqa: BLE001
        import traceback

        _set(hapi="gabim", gabim=f"{e}\n{traceback.format_exc()[-1500:]}")


def start():
    """Nis (ose vazhdon) kalimin në sfond."""
    global _thread
    if running():
        return
    _set(ndal=False)
    _thread = threading.Thread(target=run, name="renditesi-arcface", daemon=True)
    _thread.start()


def rollback():
    """Kthen të dhënat nga kopja rezervë (para kalimit) dhe kthehet te SFace."""
    src = status().get("kopja")
    if not src or not os.path.isdir(src):
        raise FileNotFoundError("Kopja rezervë nuk u gjet.")
    for name in os.listdir(src):
        s, d = os.path.join(src, name), paths.data(name)
        if os.path.isdir(s):
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(s, d)
        else:
            shutil.copy2(s, d)
    global _mem
    for p in (ai.MODEL_FILE, STATUS):
        try:
            os.remove(p)
        except OSError:
            pass
    with _lock:
        _mem = None
    ai.use_model("sface")


# ---------------- modeli (174 MB, jo në git): shkarkohet një herë nga burimi zyrtar ----------------
MODEL_URL = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip"
MODEL_ZIP_SIZE = 288_621_354
MODEL_SHA256 = "4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43"
_dl = None


def download_model():
    """Shkarkon buffalo_l.zip, nxjerr vetëm w600k_r50.onnx (kontroll me sha256) te models/; fshin zip-in."""
    import hashlib
    import tempfile
    import urllib.request
    import zipfile

    _set(shkarkimi="po", shkarkuar=0)
    tmpdir = tempfile.mkdtemp(prefix="arcface_")
    zpath = os.path.join(tmpdir, "buffalo_l.zip")
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=60) as resp, open(zpath, "wb") as out:
            got = 0
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                got += len(chunk)
                if got % (20 << 20) < (1 << 20):
                    _set(shkarkuar=got)
        with zipfile.ZipFile(zpath) as z:
            m = next(i for i in z.infolist() if i.filename.endswith("w600k_r50.onnx"))
            tmp = ai.ARCFACE + ".tmp"
            with z.open(m) as src, open(tmp, "wb") as dst:
                shutil.copyfileobj(src, dst)
        h = hashlib.sha256()
        with open(tmp, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != MODEL_SHA256:
            os.remove(tmp)
            raise ValueError("Modeli i shkarkuar nuk përputhet (sha256). U fshi.")
        os.replace(tmp, ai.ARCFACE)
        _set(shkarkimi="gati")
    except Exception as e:  # noqa: BLE001
        _set(shkarkimi="gabim", gabim_shkarkimi=str(e))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def start_download():
    global _dl
    if _dl is not None and _dl.is_alive():
        return
    _dl = threading.Thread(target=download_model, name="renditesi-arcface-shkarko", daemon=True)
    _dl.start()


def downloading():
    return _dl is not None and _dl.is_alive()

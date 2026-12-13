import hashlib
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from urllib.parse import urljoin

DEFAULT_API_HOST = "http://192.168.1.58:8742"


def normalizuj_api_host(tekst):
    t = (tekst or "").strip().rstrip("/")
    if not t:
        return DEFAULT_API_HOST
    if not t.startswith(("http://", "https://")):
        t = "http://" + t
    return t


def api_base(host):
    return normalizuj_api_host(host) + "/api/v1"


def ucitaj(putanja):
    if not putanja or not os.path.isfile(putanja):
        return {"azurirano": None, "materijali": []}
    try:
        with open(putanja, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {"azurirano": None, "materijali": []}
    if isinstance(data, list):
        return {"azurirano": None, "materijali": data}
    materijali = data.get("materijali") or data.get("items") or []
    return {"azurirano": data.get("azurirano"), "materijali": materijali}


def sacuvaj(putanja, materijali, azurirano=None):
    zapis = {
        "azurirano": azurirano or datetime.now().isoformat(timespec="seconds"),
        "materijali": materijali,
    }
    os.makedirs(os.path.dirname(putanja), exist_ok=True)
    with open(putanja, "w", encoding="utf-8") as f:
        json.dump(zapis, f, ensure_ascii=False, indent=2)
    return zapis


def sacuvaj_zapis(putanja, zapis):
    return sacuvaj(
        putanja,
        (zapis or {}).get("materijali") or [],
        (zapis or {}).get("azurirano"),
    )


def _headers(token=None):
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _http_json(url, method="GET", body=None, token=None, timeout=20, transport=None):
    headers = _headers(token)
    if transport is not None:
        status, raw = transport(method, url, body, headers)
        if status >= 400:
            raise RuntimeError(f"HTTP {status}: {raw or ''}")
        if not str(raw or "").strip():
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise RuntimeError("API nije vratio JSON.") from e

    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        poruka = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {poruka or e.reason}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Nema veze sa API-jem: {e.reason}") from e
    if not raw.strip():
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise RuntimeError("API nije vratio JSON.") from e


def izvuci_token(odgovor):
    if isinstance(odgovor, str) and odgovor.strip():
        return odgovor.strip()
    if not isinstance(odgovor, dict):
        return None
    for kljuc in ("access_token", "accessToken", "token", "bearer", "jwt"):
        v = odgovor.get(kljuc)
        if isinstance(v, str) and v.strip():
            return v.strip()
    data = odgovor.get("data")
    if isinstance(data, dict):
        t = izvuci_token(data)
        if t:
            return t
    elif isinstance(data, str) and data.strip():
        return data.strip()
    return None


def prijavi_se(host, username, password, transport=None):
    if not username:
        raise RuntimeError("Unesi korisničko ime.")
    if not password:
        raise RuntimeError("Unesi lozinku.")
    telo = {"user_name": username, "password": password}
    odgovor = _http_json(
        api_base(host) + "/users/login",
        method="POST",
        body=telo,
        transport=transport,
    )
    token = izvuci_token(odgovor)
    if not token:
        raise RuntimeError("Prijava uspela, ali u odgovoru nema Bearer tokena.")
    return token


def _lista_iz_odgovora(odgovor):
    if isinstance(odgovor, list):
        return odgovor
    if not isinstance(odgovor, dict):
        return []
    for kljuc in ("data", "items", "results", "materijali", "content"):
        v = odgovor.get(kljuc)
        if isinstance(v, list):
            return v
        if isinstance(v, dict):
            unutra = _lista_iz_odgovora(v)
            if unutra:
                return unutra
    return []


def _izvuci_url(stavka, *kljucevi):
    for k in kljucevi:
        v = stavka.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, dict):
            for kk in ("thumb_url", "thumbnail_url", "image_url", "url", "src"):
                t = v.get(kk)
                if isinstance(t, str) and t.strip():
                    return t.strip()
    return ""


def normalizuj(stavka):
    if not isinstance(stavka, dict):
        return None
    return {
        "id": str(stavka.get("id") or ""),
        "decor_code": str(stavka.get("decor_code") or ""),
        "name": str(stavka.get("name") or ""),
        "manufacturer": str(stavka.get("manufacturer") or ""),
        "length": stavka.get("length"),
        "width": stavka.get("width"),
        "thickness": stavka.get("thickness"),
        "panel_type": str(stavka.get("panel_type") or "").strip(),
        "texture": bool(stavka.get("texture")),
        "created_by": str(stavka.get("created_by") or ""),
        "image_url": _izvuci_url(stavka, "image_url", "image"),
        "thumb_url": _izvuci_url(stavka, "thumb_url", "thumbnail_url", "thumbnail"),
        "thumb_local": str(stavka.get("thumb_local") or ""),
        "texture_local": str(stavka.get("texture_local") or ""),
        "color": stavka.get("color")
        or stavka.get("hex")
        or stavka.get("hex_color")
        or stavka.get("rgb"),
    }


def preuzmi_katalog(host, token, transport=None):
    odgovor = _http_json(
        api_base(host) + "/warehouse/panel-catalog/getAll",
        method="GET",
        token=token,
        transport=transport,
    )
    materijali = []
    for s in _lista_iz_odgovora(odgovor):
        n = normalizuj(s)
        if n and n["decor_code"]:
            materijali.append(n)
    materijali.sort(key=lambda m: (m["decor_code"].lower(), m["name"].lower()))
    return materijali


def apsolutni_url(url, host):
    if not url:
        return ""
    tekst = str(url).strip()
    if not tekst:
        return ""
    if tekst.startswith(("http://", "https://")):
        return tekst
    return urljoin(normalizuj_api_host(host) + "/", tekst.lstrip("/"))


def _thumb_kes_putanja(url, thumb_dir):
    ime = hashlib.sha1(url.encode("utf-8")).hexdigest()
    return os.path.join(thumb_dir, ime)


def _thumb_osnova(materijal):
    kljuc = str((materijal or {}).get("id") or (materijal or {}).get("decor_code") or "").strip()
    if not kljuc:
        return ""
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in kljuc)[:80]


def _ext_slike(url, data):
    if data:
        if data[:3] == b"\xff\xd8\xff":
            return ".jpg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return ".png"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return ".webp"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return ".gif"
    put = (url or "").split("?")[0].lower()
    for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        if put.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext
    return ".jpg"


def upisi_thumb(materijal, data, url, thumb_dir):
    if not data:
        return ""
    os.makedirs(thumb_dir, exist_ok=True)
    osnova = _thumb_osnova(materijal)
    if not osnova:
        osnova = hashlib.sha1((url or data[:64]).encode("utf-8", errors="ignore")).hexdigest()
    ime = osnova + _ext_slike(url, data)
    put = os.path.join(thumb_dir, ime)
    with open(put, "wb") as f:
        f.write(data)
    materijal["thumb_local"] = ime
    return ime


def lokalni_thumb(materijal, thumb_dir, host):
    ime = str((materijal or {}).get("thumb_local") or "")
    if ime:
        put = ime if os.path.isabs(ime) else os.path.join(thumb_dir, os.path.basename(ime))
        if os.path.isfile(put) and os.path.getsize(put) > 0:
            return put
    osnova = _thumb_osnova(materijal)
    if osnova:
        for ext in (".jpg", ".png", ".webp", ".gif", ".jpeg"):
            put = os.path.join(thumb_dir, osnova + ext)
            if os.path.isfile(put) and os.path.getsize(put) > 0:
                return put
    url = apsolutni_url((materijal or {}).get("thumb_url") or "", host)
    if url:
        kes = _thumb_kes_putanja(url, thumb_dir)
        if os.path.isfile(kes) and os.path.getsize(kes) > 0:
            return kes
    return ""


def ucitaj_thumb_bajtove(url, thumb_dir, timeout=15):
    if not url:
        return b""
    os.makedirs(thumb_dir, exist_ok=True)
    put = _thumb_kes_putanja(url, thumb_dir)
    if os.path.isfile(put) and os.path.getsize(put) > 0:
        with open(put, "rb") as f:
            return f.read()
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "AnkaCad", "Accept": "image/*"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if data:
            with open(put, "wb") as f:
                f.write(data)
        return data or b""
    except Exception:
        return b""


def tekstura_url(materijal):
    """Ista putanja kao puna slika, sa nastavkom .jpg."""
    sirovo = str((materijal or {}).get("image_url") or "").strip()
    if not sirovo:
        return ""
    put, _, upit = sirovo.partition("?")
    nisko = put.lower()
    if nisko.endswith(".jpeg"):
        put = put[:-5] + ".jpg"
    elif not nisko.endswith(".jpg"):
        kosa = max(put.rfind("/"), put.rfind("\\"))
        tacka = put.rfind(".")
        if tacka > kosa:
            put = put[:tacka]
        put += ".jpg"
    if upit:
        return put + "?" + upit
    return put


def ime_teksture(materijal):
    osnova = _thumb_osnova(materijal)
    if not osnova:
        return ""
    return osnova + ".jpg"


def lokalna_tekstura(materijal, thumb_dir):
    for ime in (str((materijal or {}).get("texture_local") or ""), ime_teksture(materijal)):
        if not ime:
            continue
        put = ime if os.path.isabs(ime) else os.path.join(thumb_dir, os.path.basename(ime))
        if os.path.isfile(put) and os.path.getsize(put) > 0:
            return put
    return ""


def _preuzmi_bajtove(url, timeout=20):
    if not url:
        return b""
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "AnkaCad", "Accept": "image/jpeg"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read() or b""
    except Exception:
        return b""


def _upisi_teksturu(materijal, data, thumb_dir):
    if not data or data[:3] != b"\xff\xd8\xff":
        return ""
    ime = ime_teksture(materijal)
    if not ime:
        return ""
    os.makedirs(thumb_dir, exist_ok=True)
    put = os.path.join(thumb_dir, ime)
    with open(put, "wb") as fajl:
        fajl.write(data)
    materijal["texture_local"] = ime
    return ime


def preuzmi_teksture(host, materijali, thumb_dir):
    for materijal in materijali or []:
        url = apsolutni_url(tekstura_url(materijal), host)
        if not url:
            continue
        _upisi_teksturu(materijal, _preuzmi_bajtove(url), thumb_dir)
        if not materijal.get("texture_local") and lokalna_tekstura(materijal, thumb_dir):
            materijal["texture_local"] = os.path.basename(lokalna_tekstura(materijal, thumb_dir))
    return materijali


def preuzmi_thumbove(host, materijali, thumb_dir):
    for m in materijali or []:
        if lokalni_thumb(m, thumb_dir, host):
            if not m.get("thumb_local"):
                m["thumb_local"] = os.path.basename(lokalni_thumb(m, thumb_dir, host))
            continue
        url = apsolutni_url(m.get("thumb_url") or m.get("image_url") or "", host)
        if not url:
            continue
        data = ucitaj_thumb_bajtove(url, thumb_dir)
        if data:
            upisi_thumb(m, data, url, thumb_dir)
    return materijali


def azuriraj(host, username, password, cache_path, thumb_dir, transport=None):
    token = prijavi_se(host, username, password, transport=transport)
    materijali = preuzmi_katalog(host, token, transport=transport)
    if transport is None:
        preuzmi_thumbove(host, materijali, thumb_dir)
        preuzmi_teksture(host, materijali, thumb_dir)
    return sacuvaj(cache_path, materijali)

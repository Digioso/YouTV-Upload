import base64
import json
import mimetypes
import os
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import requests

# Basisordner für alle Videodateien
VIDEO_DIR = Path(r"F:\Videos\Ione Videos\Uniworld Direct")

SUPABASE_URL = "https://wpwncjaxacfycctnrpkv.supabase.co"
SUPABASE_ANON_KEY = "sb_publishable_ko7z8iBHRxyZudjTkGAKCg_U8JaNeuG"
AUTH_COOKIE_PREFIX = "sb-wpwncjaxacfycctnrpkv-auth-token"

INIT_URL = "https://you-tv.com/api/upload/init"
COMPLETE_URL = "https://you-tv.com/api/upload/complete"
STATUS_URL = "https://you-tv.com/api/upload/status/{video_id}"

CHUNK_SIZE = 6 * 1024 * 1024  # 6 MB
ENV_PATH = Path(".env")


def load_cookie_from_env() -> str:
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            if key.strip() == "YOUTV_COOKIE":
                return val.strip().strip('"').strip("'")
    if os.environ.get("YOUTV_COOKIE"):
        return os.environ["YOUTV_COOKIE"].strip()
    raise RuntimeError("Kein YOUTV_COOKIE in .env oder Umgebungsvariablen gefunden.")


def save_cookie_to_env(new_cookie: str) -> None:
    lines = []
    found = False
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("YOUTV_COOKIE="):
                lines.append(f"YOUTV_COOKIE={new_cookie}")
                found = True
            else:
                lines.append(line)
    if not found:
        lines.append(f"YOUTV_COOKIE={new_cookie}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_cookie_dict(cookie_str: str) -> dict[str, str]:
    cookies = {}
    for part in cookie_str.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            cookies[k.strip()] = v.strip()
    return cookies


def decode_supabase_session(cookie_str: str) -> dict:
    cookies = parse_cookie_dict(cookie_str)
    if AUTH_COOKIE_PREFIX in cookies:
        raw = cookies[AUTH_COOKIE_PREFIX]
    else:
        numbered = []
        for k, v in cookies.items():
            if k.startswith(AUTH_COOKIE_PREFIX + "."):
                idx = int(k.rsplit(".", 1)[1])
                numbered.append((idx, v))
        if not numbered:
            raise RuntimeError(
                f"Cookie '{AUTH_COOKIE_PREFIX}.0' nicht gefunden. Bitte Cookie-Namen mit in .env speichern!"
            )
        numbered.sort(key=lambda x: x[0])
        raw = "".join(v for _, v in numbered)

    if raw.startswith("base64-"):
        raw = raw[len("base64-"):]

    padded = raw + "=" * (-len(raw) % 4)
    decoded_bytes = base64.urlsafe_b64decode(padded.encode("ascii"))
    return json.loads(decoded_bytes.decode("utf-8"))


def encode_supabase_cookie(session: dict, existing_cookie_str: str) -> str:
    payload = json.dumps(session, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    encoded = "base64-" + base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")

    chunk_len = 3180
    cookies = parse_cookie_dict(existing_cookie_str)
    for k in list(cookies.keys()):
        if k == AUTH_COOKIE_PREFIX or k.startswith(AUTH_COOKIE_PREFIX + "."):
            del cookies[k]

    if len(encoded) <= chunk_len:
        cookies[AUTH_COOKIE_PREFIX] = encoded
    else:
        for idx, start in enumerate(range(0, len(encoded), chunk_len)):
            cookies[f"{AUTH_COOKIE_PREFIX}.{idx}"] = encoded[start : start + chunk_len]

    return "; ".join(f"{k}={v}" for k, v in cookies.items())


def ensure_fresh_cookie(cookie_str: str, force: bool = False) -> str:
    session = decode_supabase_session(cookie_str)
    expires_at = int(session.get("expires_at", 0))

    if not force and time.time() < expires_at - 120:
        return cookie_str

    refresh_token = session.get("refresh_token")
    if not refresh_token:
        raise RuntimeError("Kein refresh_token im Cookie vorhanden – bitte neu aus Firefox kopieren.")

    print("  Token abgelaufen/läuft gleich ab – erneuere über Supabase...")
    resp = requests.post(
        f"{SUPABASE_URL}/auth/v1/token?grant_type=refresh_token",
        headers={
            "apikey": SUPABASE_ANON_KEY,
            "Content-Type": "application/json",
        },
        json={"refresh_token": refresh_token},
        timeout=20,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Token-Refresh fehlgeschlagen ({resp.status_code}): {resp.text} -> Bitte frischen Cookie aus Firefox holen."
        )

    new_session = resp.json()
    if "expires_at" not in new_session:
        new_session["expires_at"] = int(time.time()) + int(new_session.get("expires_in", 3600))

    new_cookie = encode_supabase_cookie(new_session, cookie_str)
    save_cookie_to_env(new_cookie)
    print("  Token erfolgreich erneuert und in .env gespeichert.")
    return new_cookie


def b64(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def upload_video_tus(file_path: Path, content_type: str, init_data: dict) -> None:
    file_size = file_path.stat().st_size
    tus_endpoint = init_data["tusEndpoint"]
    token = init_data["token"]
    bucket = init_data["bucket"]
    object_path = init_data["objectPath"]

    upload_metadata = (
        f"bucketName {b64(bucket)},"
        f"objectName {b64(object_path)},"
        f"contentType {b64(content_type)},"
        f"cacheControl {b64('3600')}"
    )

    base_headers = {
        "Tus-Resumable": "1.0.0",
        "apikey": SUPABASE_ANON_KEY,
        "x-signature": token,
        "Content-Type": "application/offset+octet-stream",
        "Origin": "https://you-tv.com",
        "Referer": "https://you-tv.com/",
    }

    with file_path.open("rb") as f:
        first_chunk = f.read(CHUNK_SIZE)
        post_headers = {
            **base_headers,
            "Upload-Length": str(file_size),
            "Upload-Metadata": upload_metadata,
        }

        resp = requests.post(tus_endpoint, headers=post_headers, data=first_chunk, timeout=120)
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"TUS POST fehlgeschlagen ({resp.status_code}): {resp.text}")

        location = resp.headers.get("Location")
        if not location:
            raise RuntimeError("TUS POST hat keinen Location-Header zurückgegeben.")
        upload_url = urljoin(tus_endpoint, location)

        offset = int(resp.headers.get("Upload-Offset", len(first_chunk)))
        pct = (offset / file_size) * 100
        print(f"  Upload gestartet: {offset / 1e6:.1f} / {file_size / 1e6:.1f} MB ({pct:.1f}%)")

        while offset < file_size:
            f.seek(offset)
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break

            for attempt in range(1, 4):
                try:
                    patch_headers = {
                        **base_headers,
                        "Upload-Offset": str(offset),
                    }
                    patch_resp = requests.patch(
                        upload_url, headers=patch_headers, data=chunk, timeout=120
                    )
                    if patch_resp.status_code in (200, 204):
                        offset = int(patch_resp.headers.get("Upload-Offset", offset + len(chunk)))
                        pct = (offset / file_size) * 100
                        print(f"  Fortschritt: {offset / 1e6:.1f} / {file_size / 1e6:.1f} MB ({pct:.1f}%)")
                        break
                    raise RuntimeError(f"HTTP {patch_resp.status_code}: {patch_resp.text}")
                except Exception as exc:
                    if attempt == 3:
                        raise RuntimeError(f"Chunk bei Offset {offset} endgültig fehlgeschlagen: {exc}") from exc
                    print(f"  Warnung (Versuch {attempt}/3): {exc} – retry in 3s...")
                    time.sleep(3)


def upload_episode(ep: dict, cookie: str) -> str:
    cookie = ensure_fresh_cookie(cookie)
    raw_name = ep.get("file") or ep.get("filename")
    if not raw_name:
        raise ValueError(f"In episodes.json fehlt 'file' für: {ep.get('title')}")

    file_path = VIDEO_DIR / Path(raw_name).name
    if not file_path.is_file():
        raise FileNotFoundError(f"Videodatei nicht gefunden: {file_path}")

    file_size = file_path.stat().st_size
    content_type = mimetypes.guess_type(file_path.name)[0] or "video/mp4"

    def make_headers(c: str) -> dict:
        return {
            "Cookie": c,
            "Content-Type": "application/json",
            "Origin": "https://you-tv.com",
            "Referer": "https://you-tv.com/de/creator/upload",
        }

    print(f"\n[1/3] Initialisiere Upload: {file_path.name} ({file_size / 1e6:.1f} MB)")
    init_payload = {
        "filename": file_path.name,
        "contentType": content_type,
        "fileSize": file_size,
    }
    init_resp = requests.post(INIT_URL, headers=make_headers(cookie), json=init_payload, timeout=30)
    if init_resp.status_code == 401:
        cookie = ensure_fresh_cookie(cookie, force=True)
        init_resp = requests.post(INIT_URL, headers=make_headers(cookie), json=init_payload, timeout=30)
    if init_resp.status_code != 200:
        raise RuntimeError(f"/init fehlgeschlagen ({init_resp.status_code}): {init_resp.text}")

    init_json = init_resp.json()
    if not init_json.get("success"):
        raise RuntimeError(f"/init lieferte success=false: {init_json}")

    init_data = init_json["data"]
    upload_id = init_data["uploadId"]
    print(f"  uploadId: {upload_id}")

    print("[2/3] Lade Videodatei per TUS hoch...")
    upload_video_tus(file_path, content_type, init_data)

    print("[3/3] Schließe Upload ab und speichere Metadaten...")
    cookie = ensure_fresh_cookie(cookie)
    complete_payload = {
        "uploadId": upload_id,
        "metadata": {
            "title": ep["title"],
            "privacy": ep.get("privacy", "PRIVATE"),
            "tags": ep.get("tags", []),
            "categories": ep.get("categories", []),
            "language": ep.get("language", "de"),
            "aiGenerated": ep.get("aiGenerated", True),
            "contentRating": ep.get("contentRating", "PG_13"),
            "series": ep["series"],
            "accessTier": ep.get("accessTier", "free"),
        },
    }
    comp_resp = requests.post(COMPLETE_URL, headers=make_headers(cookie), json=complete_payload, timeout=30)
    if comp_resp.status_code == 401:
        cookie = ensure_fresh_cookie(cookie, force=True)
        comp_resp = requests.post(COMPLETE_URL, headers=make_headers(cookie), json=complete_payload, timeout=30)
    if comp_resp.status_code != 200:
        raise RuntimeError(f"/complete fehlgeschlagen ({comp_resp.status_code}): {comp_resp.text}")

    comp_json = comp_resp.json()
    video_id = comp_json["data"]["videoId"]
    print(f"  Fertig! videoId: {video_id}")
    print(f"  Creator-Link: https://you-tv.com/de/creator/content/{video_id}")

    status_resp = requests.get(
        STATUS_URL.format(video_id=video_id),
        headers={"Cookie": cookie},
        timeout=15,
    )
    if status_resp.status_code == 200:
        print(f"  Status-API: {status_resp.text}")

    return cookie


def main() -> None:
    cookie = load_cookie_from_env()
    episodes = json.loads(Path("episodes.json").read_text(encoding="utf-8"))

    for i, ep in enumerate(episodes, start=1):
        print(f"=== Episode {i}/{len(episodes)}: {ep['title']} ===")
        cookie = upload_episode(ep, cookie)
        if i < len(episodes):
            time.sleep(3)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\nFEHLER: {e}", file=sys.stderr)
        sys.exit(1)
import json, math, os, re, tempfile
from pathlib import Path
from themes import BY_ID, DEFAULT_THEMES
from accounts import POKESIGMA_URL, valid_url

MIN_ZOOM = 0.5
MAX_ZOOM = 2.0
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
SAFE_PROFILE = re.compile(r"conta-[A-Za-z0-9_-]{1,64}\Z")


def defaults():
    return dict(
        version=6,
        layout="sidebar7",
        grid=True,
        auto_retry=True,
        sidebar_visible=True,
        header_visible=True,
        animations=True,
        notifications=True,
        background_mode="running",
        accounts=[],
        visible_ids=[],
        focus_restore_ids=[],
        selected_id=None,
        window=dict(width=1200, height=800, maximized=False),
    )


def normalize(raw):
    result = defaults()
    if not isinstance(raw, dict):
        return result
    for key in (
        "grid",
        "auto_retry",
        "sidebar_visible",
        "header_visible",
        "animations",
        "notifications",
    ):
        if type(raw.get(key)) is bool:
            result[key] = raw[key]
    if raw.get("layout") != "sidebar7":
        result.update(sidebar_visible=True, header_visible=True)
    ids = set()
    profiles = set()
    for index, source in enumerate(
        raw.get("accounts", []) if isinstance(raw.get("accounts"), list) else []
    ):
        if not isinstance(source, dict):
            continue
        key = source.get("id")
        if not isinstance(key, str) or not SAFE_ID.fullmatch(key) or key in ids:
            key = f"legacy-{index + 1}"
        while key in ids:
            key += "-x"
        profile = source.get("profile")
        if (
            not isinstance(profile, str)
            or not SAFE_PROFILE.fullmatch(profile)
            or profile in profiles
        ):
            profile = (
                f"conta-{index + 1}" if source.get("id") is None else "conta-" + key
            )
        while profile in profiles:
            profile += "-x"
        url = source.get("url", POKESIGMA_URL)
        if not valid_url(url):
            continue
        name = source.get("name", "")
        name = " ".join(name.split())[:48] if isinstance(name, str) else ""
        zoom = source.get("zoom", 1)
        zoom = (
            round(max(MIN_ZOOM, min(MAX_ZOOM, zoom)), 2)
            if type(zoom) in (float, int) and math.isfinite(zoom)
            else 1
        )
        theme = source.get("theme")
        if not isinstance(theme, str) or theme not in BY_ID:
            theme = DEFAULT_THEMES[index % 2]
        account = dict(
            id=key,
            profile=profile,
            name=name or f"Conta {index + 1}",
            url=url,
            theme=theme,
            zoom=zoom,
            muted=source.get("muted") is True,
        )
        result["accounts"].append(account)
        ids.add(key)
        profiles.add(profile)
    visible = raw.get("visible_ids")
    if isinstance(visible, list):
        for key in visible:
            if isinstance(key, str) and key in ids and key not in result["visible_ids"]:
                result["visible_ids"].append(key)
            if len(result["visible_ids"]) == 2:
                break
    else:
        result["visible_ids"] = [a["id"] for a in result["accounts"][:2]]
    restore = raw.get("focus_restore_ids", [])
    if isinstance(restore, list):
        for key in restore:
            if (
                isinstance(key, str)
                and key in ids
                and key not in result["focus_restore_ids"]
            ):
                result["focus_restore_ids"].append(key)
            if len(result["focus_restore_ids"]) == 2:
                break
    selected = raw.get("selected_id")
    result["selected_id"] = (
        selected
        if isinstance(selected, str) and selected in ids
        else (
            result["visible_ids"][0]
            if result["visible_ids"]
            else (result["accounts"][0]["id"] if result["accounts"] else None)
        )
    )
    if not result["grid"]:
        result["visible_ids"] = [result["selected_id"]] if result["selected_id"] else []
    window = raw.get("window")
    if isinstance(window, dict):
        for key, minimum in [("width", 640), ("height", 480)]:
            if type(window.get(key)) is int:
                result["window"][key] = max(minimum, min(8192, window[key]))
        if type(window.get("maximized")) is bool:
            result["window"]["maximized"] = window["maximized"]
    return result


def load(path):
    try:
        return normalize(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return defaults()


def save(path, settings):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".preferences-",
            delete=False,
        ) as stream:
            pending = Path(stream.name)
            json.dump(normalize(settings), stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, path)
    finally:
        if pending and pending.exists():
            pending.unlink()

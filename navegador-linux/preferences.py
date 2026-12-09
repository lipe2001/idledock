import json, math, os, re, tempfile
from pathlib import Path
from themes import BY_ID, DEFAULT_THEMES
from accounts import POKESIGMA_URL, clean_group, valid_url
from deck_features import PALETTES

MIN_ZOOM = 0.5
MAX_ZOOM = 2.0
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
SAFE_PROFILE = re.compile(r"conta-[A-Za-z0-9_-]{1,64}\Z")


def defaults():
    return dict(
        version=7,
        palette="ocean",
        active_group="",
        group_views={},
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
            group=clean_group(source.get("group")),
            zoom=zoom,
            muted=source.get("muted") is True,
        )
        result["accounts"].append(account)
        ids.add(key)
        profiles.add(profile)
    palette = raw.get("palette")
    if isinstance(palette, str) and palette in PALETTES:
        result["palette"] = palette
    groups = {a["group"] for a in result["accounts"]}
    group = clean_group(raw.get("active_group"))
    result["active_group"] = group if group in groups else ""
    valid_for_group = (
        {a["id"] for a in result["accounts"] if not group or a["group"] == group}
        if group in groups
        else ids
    )
    group_views = raw.get("group_views")
    if isinstance(group_views, dict):
        for label, keys in group_views.items():
            if label in groups | {""} and isinstance(keys, list):
                allowed_ids = {
                    a["id"]
                    for a in result["accounts"]
                    if not label or a["group"] == label
                }
                result["group_views"][label] = list(
                    dict.fromkeys(
                        k for k in keys if isinstance(k, str) and k in allowed_ids
                    )
                )[:2]
    visible = raw.get("visible_ids")
    if isinstance(visible, list):
        for key in visible:
            if (
                isinstance(key, str)
                and key in valid_for_group
                and key not in result["visible_ids"]
            ):
                result["visible_ids"].append(key)
            if len(result["visible_ids"]) == 2:
                break
    else:
        result["visible_ids"] = [
            a["id"] for a in result["accounts"] if a["id"] in valid_for_group
        ][:2]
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
    visible_ids = result["visible_ids"]
    result["selected_id"] = (
        selected if selected in visible_ids else next(iter(visible_ids), None)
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

import base64
import io
import json
import os
import re
import urllib.parse
import qrcode
import requests
from PIL import Image, ImageDraw, ImageFont
import streamlit as st

st.set_page_config(
    page_title="LiillyStudio QR",
    page_icon="▣",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2rem;
        max-width: 1180px;
    }
    div[data-testid="stColorPicker"] > div {
        width: 56px !important;
        height: 48px !important;
    }
    div[data-testid="stColorPicker"] button,
    div[data-testid="stColorPicker"] > div > div {
        width: 56px !important;
        height: 48px !important;
        border: 3.5px solid #222222 !important;
        border-radius: 8px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DEFAULT_PRESETS = {
    "Website / Link": "https://",
    "Instagram": "https://www.instagram.com/",
    "Facebook": "https://www.facebook.com/",
    "TikTok": "https://www.tiktok.com/@",
    "WhatsApp": "https://wa.me/",
    "Google Maps": "https://www.google.com/maps/search/?api=1&query=",
    "Phone Call": "tel:",
    "Wifi": "WIFI:T:WPA;S:;P:;;",
}

CARD_FORMATS = {
    "Business Card (1000x600 px)": (1000, 600),
    "Table Tent / Flyer (1200x1600 px)": (1200, 1600),
    "Counter Square (1200x1200 px)": (1200, 1200),
}

SHEET_LAYOUTS = {
    "Single Card (High-Res)": None,
    "A4 — Auto Fit Grid": (2480, 3508),
    "A5 — Auto Fit Grid": (1748, 2480),
    "US Letter — Auto Fit Grid": (2550, 3300),
}


def _github_config():
    try:
        secrets = st.secrets
    except Exception:
        secrets = {}
    token = secrets.get("GITHUB_TOKEN", "")
    repo = secrets.get("GITHUB_REPO", "soukhandmade-lab/liillystudio-qr-card")
    path = secrets.get("GITHUB_PRESETS_PATH", "custom_presets.json")
    branch = secrets.get("GITHUB_BRANCH", "main")
    vcards_dir = secrets.get("GITHUB_VCARDS_DIR", "vcards").strip("/")
    return token, repo, path, branch, vcards_dir


def _gh_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _sanitize_vcf_filename(name: str) -> str:
    base = (name or "contact").strip()
    if base.lower().endswith(".vcf"):
        base = base[:-4]
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", base).strip("-").lower()
    return f"{slug or 'contact'}.vcf"


def upload_vcf_to_github(vcf_content: str, filename: str) -> tuple[bool, str, str]:
    """Publie un fichier .vcf sur GitHub et retourne (ok, raw_url, message)."""
    token, repo, _, branch, vcards_dir = _github_config()
    safe_name = _sanitize_vcf_filename(filename)
    file_path = f"{vcards_dir}/{safe_name}" if vcards_dir else safe_name
    raw_url = f"https://raw.githubusercontent.com/{repo}/refs/heads/{branch}/{file_path}"

    if not token:
        return False, "", "GITHUB_TOKEN missing in Streamlit Secrets."

    api_url = f"https://api.github.com/repos/{repo}/contents/{file_path}"
    sha = None
    try:
        get_resp = requests.get(api_url, headers=_gh_headers(token), params={"ref": branch}, timeout=8)
        if get_resp.status_code == 200:
            sha = get_resp.json().get("sha")

        content_bytes = vcf_content.encode("utf-8")
        payload = {
            "message": f"Add/update vCard {safe_name}",
            "content": base64.b64encode(content_bytes).decode("ascii"),
            "branch": branch,
        }
        if sha:
            payload["sha"] = sha

        put_resp = requests.put(api_url, headers=_gh_headers(token), json=payload, timeout=8)
        if put_resp.status_code in (200, 201):
            return True, raw_url, f"Uploaded to GitHub ({file_path})."
        detail = ""
        try:
            detail = put_resp.json().get("message", "")
        except Exception:
            detail = put_resp.text[:120]
        return False, "", f"GitHub upload error ({put_resp.status_code}): {detail}"
    except Exception as exc:
        return False, "", f"GitHub upload failed: {exc}"


def load_presets_from_github() -> tuple[dict[str, str], str | None, str]:
    token, repo, path, branch, _ = _github_config()
    if not token:
        return dict(DEFAULT_PRESETS), None, "Local session only (GITHUB_TOKEN missing)."
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    try:
        resp = requests.get(url, headers=_gh_headers(token), params={"ref": branch}, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            sha = data.get("sha")
            raw_b64 = data.get("content", "")
            decoded = base64.b64decode(raw_b64).decode("utf-8")
            parsed = json.loads(decoded)
            if isinstance(parsed, dict) and parsed:
                merged = {str(k): str(v) for k, v in parsed.items() if str(k) != "Contact (vCard)"}
                if "Wifi" not in merged or not merged["Wifi"].startswith("WIFI:"):
                    merged["Wifi"] = DEFAULT_PRESETS["Wifi"]
                return merged, sha, f"Loaded from GitHub ({path})."
        if resp.status_code == 404:
            return dict(DEFAULT_PRESETS), None, f"Defaults loaded ({path} will be created on first save)."
        return dict(DEFAULT_PRESETS), None, f"GitHub load warning ({resp.status_code})."
    except Exception as exc:
        return dict(DEFAULT_PRESETS), None, f"GitHub load error: {exc}"


def save_presets_to_github(presets_dict: dict[str, str]) -> tuple[bool, str]:
    token, repo, path, branch, _ = _github_config()
    if not token:
        return False, "GITHUB_TOKEN missing in Streamlit Secrets."

    clean_presets = {k: v for k, v in presets_dict.items() if k != "Contact (vCard)"}
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    sha = st.session_state.get("presets_file_sha")

    try:
        if not sha:
            get_resp = requests.get(url, headers=_gh_headers(token), params={"ref": branch}, timeout=8)
            if get_resp.status_code == 200:
                sha = get_resp.json().get("sha")

        content_bytes = json.dumps(clean_presets, indent=2, ensure_ascii=False).encode("utf-8")
        payload = {
            "message": "Update custom QR presets",
            "content": base64.b64encode(content_bytes).decode("ascii"),
            "branch": branch,
        }
        if sha:
            payload["sha"] = sha

        put_resp = requests.put(url, headers=_gh_headers(token), json=payload, timeout=8)
        if put_resp.status_code in (200, 201):
            new_sha = put_resp.json().get("content", {}).get("sha")
            if new_sha:
                st.session_state.presets_file_sha = new_sha
            return True, f"Saved to GitHub ({path})."
        detail = ""
        try:
            detail = put_resp.json().get("message", "")
        except Exception:
            detail = put_resp.text[:120]
        return False, f"GitHub save error ({put_resp.status_code}): {detail}"
    except Exception as exc:
        return False, f"GitHub save failed: {exc}"


if "presets_loaded" not in st.session_state:
    loaded_presets, loaded_sha, load_msg = load_presets_from_github()
    st.session_state.presets = loaded_presets if loaded_presets else dict(DEFAULT_PRESETS)
    st.session_state.presets_file_sha = loaded_sha
    st.session_state.presets_loaded = True
    st.session_state.sync_notice = load_msg
    st.session_state.sync_ok = True

if "checked_presets" not in st.session_state:
    st.session_state.checked_presets = {"Website / Link": True}
if "preset_values" not in st.session_state:
    st.session_state.preset_values = dict(st.session_state.presets)
if "wifi_prev_checked" not in st.session_state:
    st.session_state.wifi_prev_checked = False
if "vcard_data" not in st.session_state:
    st.session_state.vcard_data = {
        "fn": "",
        "ln": "",
        "org": "",
        "title": "",
        "phone": "",
        "email": "",
        "address": "",
        "url": "",
    }
if "custom_vcard_text" not in st.session_state:
    st.session_state.custom_vcard_text = ""
if "vcard_filename" not in st.session_state:
    st.session_state.vcard_filename = "contact-client.vcf"
if "vcard_github_url" not in st.session_state:
    st.session_state.vcard_github_url = ""
if "vcard_status_msg" not in st.session_state:
    st.session_state.vcard_status_msg = ""
if "vcard_status_ok" not in st.session_state:
    st.session_state.vcard_status_ok = True
if "include_vcard_in_qr" not in st.session_state:
    st.session_state.include_vcard_in_qr = False
if "wifi_data" not in st.session_state:
    st.session_state.wifi_data = {
        "ssid": "",
        "password": "",
        "security": "WPA",
        "hidden": False,
    }
if "sync_notice" not in st.session_state:
    st.session_state.sync_notice = ""
if "sync_ok" not in st.session_state:
    st.session_state.sync_ok = True


def _escape_wifi_field(val: str) -> str:
    return (
        (val or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(":", "\\:")
        .replace(",", "\\,")
    )


def build_wifi_string(wf: dict) -> str:
    ssid = _escape_wifi_field(wf.get("ssid", "").strip())
    password = _escape_wifi_field(wf.get("password", ""))
    security = (wf.get("security") or "WPA").strip()
    hidden = bool(wf.get("hidden", False))

    if security == "None":
        auth_type = "nopass"
        pwd_part = ""
    else:
        auth_type = security
        pwd_part = password

    hidden_part = "H:true;" if hidden else ""
    return f"WIFI:T:{auth_type};S:{ssid};P:{pwd_part};{hidden_part};"


def build_vcard_from_form(vc: dict) -> str:
    fn = vc.get("fn", "").strip()
    ln = vc.get("ln", "").strip()
    org = vc.get("org", "").strip()
    job_title = vc.get("title", "").strip()
    phone = vc.get("phone", "").strip()
    email = vc.get("email", "").strip()
    address = vc.get("address", "").strip()
    url = vc.get("url", "").strip()

    full_name = f"{fn} {ln}".strip() or org or "Contact"
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{ln};{fn};;;",
        f"FN:{full_name}",
    ]
    if org:
        lines.append(f"ORG:{org}")
    if job_title:
        lines.append(f"TITLE:{job_title}")
    if phone:
        lines.append(f"TEL;TYPE=CELL:{phone}")
    if email:
        lines.append(f"EMAIL:{email}")
    if address:
        lines.append(f"ADR;TYPE=HOME:;;{address};;;")
    if url:
        lines.append(f"URL:{url}")
    lines.append("END:VCARD")
    return "\n".join(lines)


def get_active_vcard_string() -> str:
    custom = (st.session_state.custom_vcard_text or "").strip()
    if custom:
        return custom
    return build_vcard_from_form(st.session_state.vcard_data)


@st.dialog("Add Preset")
def add_preset_dialog():
    name = st.text_input("Name (e.g., LinkedIn, Google Reviews):", placeholder="")
    base_url = st.text_input("Base URL (with example if needed):", value="https://")
    if st.button("Save", type="primary"):
        clean_name = name.strip()
        clean_url = base_url.strip()
        if clean_name:
            st.session_state.presets[clean_name] = clean_url
            st.session_state.preset_values[clean_name] = clean_url
            st.session_state.checked_presets[clean_name] = True
            ok, msg = save_presets_to_github(st.session_state.presets)
            st.session_state.sync_ok = ok
            st.session_state.sync_notice = msg
            st.rerun()
        else:
            st.warning("Please enter a preset name.")


@st.dialog("vCard Form")
def vcard_form_dialog():
    vc = st.session_state.vcard_data
    c1, c2 = st.columns(2)
    fn = c1.text_input("First Name:", value=vc.get("fn", ""))
    ln = c2.text_input("Last Name:", value=vc.get("ln", ""))
    c_org, c_title = st.columns(2)
    org = c_org.text_input("Company / Brand:", value=vc.get("org", ""))
    job_title = c_title.text_input("Role / Title (optional):", value=vc.get("title", ""))
    c3, c4 = st.columns(2)
    phone = c3.text_input("Phone (with +country code):", value=vc.get("phone", ""))
    email = c4.text_input("Email:", value=vc.get("email", ""))
    c5, c6 = st.columns(2)
    address = c5.text_input("City / Address (optional):", value=vc.get("address", ""))
    url = c6.text_input("Website (optional):", value=vc.get("url", ""))
    file_slug = st.text_input("File Name (.vcf):", value=st.session_state.vcard_filename)
    publish_now = st.checkbox("Upload & get GitHub link immediately", value=True)

    if st.button("Save Contact", type="primary"):
        st.session_state.vcard_data = {
            "fn": fn.strip(),
            "ln": ln.strip(),
            "org": org.strip(),
            "title": job_title.strip(),
            "phone": phone.strip(),
            "email": email.strip(),
            "address": address.strip(),
            "url": url.strip(),
        }
        st.session_state.custom_vcard_text = ""
        st.session_state.vcard_filename = _sanitize_vcf_filename(file_slug)

        if publish_now:
            vcf_str = build_vcard_from_form(st.session_state.vcard_data)
            ok, raw_url, msg = upload_vcf_to_github(vcf_str, st.session_state.vcard_filename)
            st.session_state.vcard_status_ok = ok
            st.session_state.vcard_status_msg = msg
            if ok:
                st.session_state.vcard_github_url = raw_url
        st.rerun()


@st.dialog("Wifi Form")
def wifi_form_dialog():
    wf = st.session_state.wifi_data
    ssid = st.text_input("Network Name (SSID):", value=wf.get("ssid", ""), placeholder="MyCoffeeShop_WiFi")
    password = st.text_input("Password:", value=wf.get("password", ""), type="password")
    sec_options = ["WPA", "WPA3", "None"]
    current_sec = wf.get("security", "WPA")
    if current_sec not in sec_options:
        current_sec = "WPA"
    security = st.selectbox("Security Type:", sec_options, index=sec_options.index(current_sec))
    hidden = st.checkbox("Hidden Network", value=bool(wf.get("hidden", False)))

    if st.button("Save Wifi", type="primary"):
        st.session_state.wifi_data = {
            "ssid": ssid.strip(),
            "password": password,
            "security": security,
            "hidden": hidden,
        }
        st.session_state.checked_presets["Wifi"] = True
        st.session_state.wifi_prev_checked = True
        st.rerun()


def load_font(size: int, bold: bool = False):
    font_paths = (
        [
            "arialbd.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        ]
        if bold
        else [
            "arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        ]
    )
    for path in font_paths:
        if os.path.exists(path) or not ("/" in path or "\\" in path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _draw_border_rect(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, color: str, thickness: int):
    for i in range(max(1, thickness)):
        draw.rectangle([x0 + i, y0 + i, x1 - i, y1 - i], outline=color)


def normalize_single_link(preset_name: str, raw_link: str) -> str:
    val = (raw_link or "").strip()
    if not val:
        return ""
    if preset_name == "Phone Call":
        return val if val.startswith("tel:") else f"tel:{val}"
    if preset_name == "Google Maps" and not val.startswith(("http://", "https://")):
        return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(val)}"
    if not val.startswith(("http://", "https://", "tel:", "mailto:")):
        return "https://" + val
    return val


def build_qr_payload(
    active_items: dict[str, str],
    wifi_checked: bool,
    wf_data: dict,
    include_vcard: bool,
    vcard_str: str,
) -> str:
    """Construit le payload du QR code uniquement à partir des éléments choisis pour le QR code."""
    normalized_links = {
        k: normalize_single_link(k, v)
        for k, v in active_items.items()
        if k != "Wifi" and (v or "").strip()
    }
    wifi_str = build_wifi_string(wf_data)
    valid_entries = [(k, v) for k, v in normalized_links.items() if v not in ("https://", "http://", "tel:")]

    if include_vcard and vcard_str.strip():
        return vcard_str.strip()

    if wifi_checked and not valid_entries:
        return wifi_str

    if wifi_checked and valid_entries:
        parts = [f"Wifi: {wifi_str}"]
        parts.extend(f"{k}: {v}" for k, v in valid_entries)
        return "\n".join(parts)

    if len(valid_entries) == 1:
        return valid_entries[0][1]

    if len(valid_entries) > 1:
        return "\n".join(f"{k}: {v}" for k, v in valid_entries)

    return "https://liillystudio.com"


def generate_card_image(
    payload: str,
    card_format: str,
    fg_color: str,
    bg_color: str,
    card_bg: str,
    title_text: str,
    subtitle_text: str,
    logo_bytes: bytes | None,
    show_border: bool,
    show_band: bool,
    band_color: str,
    band_height_pct: int,
    band_pos: str,
) -> Image.Image:
    card_w, card_h = CARD_FORMATS.get(card_format, (1000, 600))
    card = Image.new("RGB", (card_w, card_h), card_bg)
    draw = ImageDraw.Draw(card)

    is_landscape = card_w > card_h
    margin = 24 if is_landscape else 36
    bw = (4 if is_landscape else 5) if show_border else 0

    frame_left = margin + bw
    frame_right = card_w - margin - bw
    frame_top = margin + bw
    frame_bottom = card_h - margin - bw
    frame_w = max(120, frame_right - frame_left)
    frame_h = max(120, frame_bottom - frame_top)

    band_px = int(frame_h * (max(4, min(28, band_height_pct)) / 100.0)) if show_band else 0
    band_px = min(band_px, max(12, int(frame_h * 0.25)))

    if show_band and band_px > 0:
        if band_pos == "Top":
            draw.rectangle([frame_left, frame_top, frame_right, frame_top + band_px], fill=band_color)
            inner_top = frame_top + band_px + 12
            inner_bottom = frame_bottom - 12
        else:
            band_y0 = frame_bottom - band_px
            draw.rectangle([frame_left, band_y0, frame_right, frame_bottom], fill=band_color)
            inner_top = frame_top + 12
            inner_bottom = band_y0 - 12
    else:
        inner_top = frame_top + 14
        inner_bottom = frame_bottom - 14

    title_clean = (title_text or "").strip()
    sub_clean = (subtitle_text or "").strip()

    title_size = 36 if is_landscape else 76
    sub_size = 28 if is_landscape else 52

    font_title = load_font(title_size, bold=True) if title_clean else None
    font_sub = load_font(sub_size, bold=True) if sub_clean else None

    title_h = 0
    if title_clean and font_title:
        tb = draw.textbbox((0, 0), title_clean, font=font_title)
        title_h = tb[3] - tb[1]

    sub_h = 0
    if sub_clean and font_sub:
        sb = draw.textbbox((0, 0), sub_clean, font=font_sub)
        sub_h = sb[3] - sb[1]

    top_zone_h = (title_h + 16) if title_clean else 6
    bottom_zone_h = (sub_h + 16) if sub_clean else 6

    avail_h = max(140, (inner_bottom - inner_top) - top_zone_h - bottom_zone_h)
    avail_w = max(140, frame_w - 60)
    qr_size = max(140, min(avail_w, avail_h))

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=18,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color=fg_color, back_color=bg_color).convert("RGBA")
    qr_img = qr_img.resize((qr_size, qr_size), Image.Resampling.NEAREST)

    if logo_bytes:
        try:
            logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
            logo_max = int(qr_size * 0.22)
            logo.thumbnail((logo_max, logo_max), Image.Resampling.LANCZOS)
            pad = 10 if is_landscape else 14
            badge = Image.new("RGBA", (logo.width + pad * 2, logo.height + pad * 2), bg_color)
            badge.paste(logo, (pad, pad), logo)
            qr_img.paste(badge, ((qr_size - badge.width) // 2, (qr_size - badge.height) // 2), badge)
        except Exception:
            pass

    center_x = (frame_left + frame_right) // 2
    qr_x = center_x - qr_size // 2
    qr_y = inner_top + top_zone_h + (avail_h - qr_size) // 2

    if title_clean and font_title:
        tb = draw.textbbox((0, 0), title_clean, font=font_title)
        tw = tb[2] - tb[0]
        ty = inner_top + max(0, (top_zone_h - title_h) // 2) - tb[1]
        draw.text((center_x - tw // 2, ty), title_clean, fill=fg_color, font=font_title)

    card.paste(qr_img.convert("RGB"), (qr_x, qr_y))

    if sub_clean and font_sub:
        sb = draw.textbbox((0, 0), sub_clean, font=font_sub)
        sw = sb[2] - sb[0]
        bottom_slot_top = inner_bottom - bottom_zone_h
        sy = bottom_slot_top + max(0, (bottom_zone_h - sub_h) // 2) - sb[1]
        draw.text((center_x - sw // 2, sy), sub_clean, fill=fg_color, font=font_sub)

    if show_border and bw > 0:
        _draw_border_rect(draw, margin, margin, card_w - margin, card_h - margin, fg_color, bw)

    return card


def compose_sheet(card: Image.Image, card_format: str, sheet_mode: str) -> Image.Image:
    page_size = SHEET_LAYOUTS.get(sheet_mode)
    if page_size is None:
        return card

    page_w, page_h = page_size
    if card_format == "Business Card (1000x600 px)":
        cols, rows, pad = (2, 5, 45) if page_h > 3000 else (2, 3, 45)
    elif card_format == "Counter Square (1200x1200 px)":
        cols, rows, pad = (2, 3, 60) if page_h > 3000 else (1, 2, 60)
    else:
        cols, rows, pad = (2, 2, 70) if page_h > 3000 else (1, 2, 60)

    sheet = Image.new("RGB", (page_w, page_h), "#FFFFFF")
    draw = ImageDraw.Draw(sheet)

    cell_w = page_w // cols
    cell_h = page_h // rows
    scale = min((cell_w - pad * 2) / card.width, (cell_h - pad * 2) / card.height)
    new_w = max(1, int(card.width * scale))
    new_h = max(1, int(card.height * scale))
    resized_card = card.resize((new_w, new_h), Image.Resampling.LANCZOS)

    for r in range(rows):
        for c in range(cols):
            x = c * cell_w + (cell_w - new_w) // 2
            y = r * cell_h + (cell_h - new_h) // 2
            sheet.paste(resized_card, (x, y))
            _draw_border_rect(draw, x, y, x + new_w, y + new_h, "#BBBBBB", 2)

    return sheet


def single_color_row(label: str, default_hex: str, key: str) -> str:
    c_lbl, c_box = st.columns([4, 1], vertical_alignment="center")
    with c_lbl:
        st.markdown(f"**{label}**")
    with c_box:
        return st.color_picker(label, value=default_hex, key=key, label_visibility="collapsed")


st.title("LiillyStudio QR")
st.caption("Custom QR codes & printable cards")

left_col, right_col = st.columns([1.2, 0.8], gap="large")

with left_col:
    head_c1, head_c2 = st.columns([3, 1], vertical_alignment="center")
    with head_c1:
        st.subheader("1. QR Destination Links & Presets (Checkboxes)")
    with head_c2:
        if st.button("+ Add Preset", use_container_width=True):
            add_preset_dialog()

    if st.session_state.sync_notice and not st.session_state.sync_ok:
        st.error(st.session_state.sync_notice)

    preset_names = [k for k in st.session_state.presets.keys() if k != "Contact (vCard)"]
    if not preset_names:
        st.session_state.presets = dict(DEFAULT_PRESETS)
        preset_names = list(st.session_state.presets.keys())
    if "Wifi" not in preset_names:
        st.session_state.presets["Wifi"] = DEFAULT_PRESETS["Wifi"]
        preset_names.append("Wifi")

    active_items: dict[str, str] = {}
    open_wifi_popup = False

    for p_name in preset_names:
        default_checked = st.session_state.checked_presets.get(p_name, False)
        row_c1, row_c2, row_c3 = st.columns([1.35, 2.35, 0.45], vertical_alignment="center")

        with row_c1:
            is_checked = st.checkbox(p_name, value=default_checked, key=f"chk_{p_name}")
            st.session_state.checked_presets[p_name] = is_checked

        if p_name == "Wifi":
            if is_checked and not st.session_state.wifi_prev_checked:
                open_wifi_popup = True
            st.session_state.wifi_prev_checked = is_checked

            with row_c2:
                if is_checked:
                    wf = st.session_state.wifi_data
                    ssid_lbl = wf.get("ssid", "").strip()
                    sec_lbl = wf.get("security", "WPA")
                    wifi_summary = f"SSID: {ssid_lbl} ({sec_lbl})" if ssid_lbl else "Click Edit to enter SSID & password"
                    st.text_input(
                        f"{p_name} summary",
                        value=wifi_summary,
                        disabled=True,
                        label_visibility="collapsed",
                        key=f"wf_disp_{p_name}",
                    )
                else:
                    st.caption("Check to open Wi-Fi form (SSID & password)")

            with row_c3:
                if is_checked and st.button("Edit", key="edit_wifi_btn", use_container_width=True):
                    open_wifi_popup = True
        else:
            with row_c2:
                if is_checked:
                    current_val = st.session_state.preset_values.get(p_name, st.session_state.presets.get(p_name, ""))
                    new_val = st.text_input(
                        f"{p_name} URL",
                        value=current_val,
                        label_visibility="collapsed",
                        key=f"url_input_{p_name}",
                    )
                    st.session_state.preset_values[p_name] = new_val
                    active_items[p_name] = new_val
                else:
                    st.caption(st.session_state.presets.get(p_name, ""))

            with row_c3:
                if p_name not in DEFAULT_PRESETS:
                    if st.button("✕", key=f"del_{p_name}", help=f"Delete {p_name}"):
                        del st.session_state.presets[p_name]
                        st.session_state.checked_presets.pop(p_name, None)
                        st.session_state.preset_values.pop(p_name, None)
                        ok, msg = save_presets_to_github(st.session_state.presets)
                        st.session_state.sync_ok = ok
                        st.session_state.sync_notice = msg
                        st.rerun()

    if open_wifi_popup:
        wifi_form_dialog()

    st.divider()
    st.subheader("Save Contact Link & .vcf File (Canva Button — Independent from QR)")

    vc_top1, vc_top2 = st.columns([2.2, 1.0], vertical_alignment="center")
    with vc_top1:
        vc = st.session_state.vcard_data
        vc_label = f"{vc.get('fn', '')} {vc.get('ln', '')}".strip() or vc.get("org", "") or "No contact filled yet"
        st.caption(f"Current contact: **{vc_label}**")
    with vc_top2:
        if st.button("Open vCard Form", use_container_width=True):
            vcard_form_dialog()

    uploaded_vcf = st.file_uploader("Or upload an existing .vcf file", type=["vcf"], key="vcf_file_uploader")
    if uploaded_vcf is not None:
        raw_bytes = uploaded_vcf.getvalue()
        st.session_state.custom_vcard_text = raw_bytes.decode("utf-8", errors="replace")
        st.session_state.vcard_filename = _sanitize_vcf_filename(uploaded_vcf.name)

    current_vcard_str = get_active_vcard_string()

    fn_col1, fn_col2 = st.columns([2.4, 1.2], vertical_alignment="bottom")
    with fn_col1:
        chosen_vcf_name = st.text_input("vCard file name on GitHub:", value=st.session_state.vcard_filename)
        st.session_state.vcard_filename = _sanitize_vcf_filename(chosen_vcf_name)
    with fn_col2:
        if st.button("Get Direct GitHub Link", type="primary", use_container_width=True):
            ok, raw_url, msg = upload_vcf_to_github(current_vcard_str, st.session_state.vcard_filename)
            st.session_state.vcard_status_ok = ok
            st.session_state.vcard_status_msg = msg
            if ok:
                st.session_state.vcard_github_url = raw_url

    if st.session_state.vcard_status_msg:
        if st.session_state.vcard_status_ok:
            st.success(st.session_state.vcard_status_msg)
        else:
            st.warning(st.session_state.vcard_status_msg)

    st.text_input(
        "Direct vCard URL (paste on Canva 'Save Contact' button):",
        value=st.session_state.vcard_github_url,
        placeholder="Click 'Get Direct GitHub Link' after filling or uploading .vcf",
    )

    dl_c1, dl_c2, dl_c3 = st.columns(3)
    dl_c1.download_button(
        "Download .vcf",
        data=current_vcard_str.encode("utf-8"),
        file_name=st.session_state.vcard_filename,
        mime="text/vcard",
        use_container_width=True,
    )
    with dl_c2:
        st.session_state.include_vcard_in_qr = st.checkbox(
            "Encode vCard in QR",
            value=st.session_state.include_vcard_in_qr,
            help="Keep unchecked so editing/uploading the vCard never changes your QR code.",
        )
    with dl_c3:
        with st.expander("Preview .vcf"):
            st.code(current_vcard_str, language="text")

    wifi_checked = st.session_state.checked_presets.get("Wifi", False)
    payload = build_qr_payload(
        active_items=active_items,
        wifi_checked=wifi_checked,
        wf_data=st.session_state.wifi_data,
        include_vcard=st.session_state.include_vcard_in_qr,
        vcard_str=current_vcard_str,
    )

    st.subheader("2. Text, Format & Print Layout")
    t1, t2 = st.columns(2)
    title_text = t1.text_input("Top Title", value="SCAN ME")
    subtitle_text = t2.text_input("Bottom Label", value="@liillystudio")

    f1, f2 = st.columns(2)
    card_format = f1.selectbox("Format:", list(CARD_FORMATS.keys()))
    sheet_mode = f2.selectbox("Print Layout:", list(SHEET_LAYOUTS.keys()))

    with st.expander("Colors, Adjustable Band & Logo", expanded=True):
        fg_color = single_color_row("QR & Text Color", "#000000", "fg_picker")
        bg_color = single_color_row("QR Background", "#FFFFFF", "qrbg_picker")
        card_bg = single_color_row("Card Background", "#FFFFFF", "cardbg_picker")

        st.divider()
        b_top1, b_top2 = st.columns([2, 1], vertical_alignment="center")
        with b_top1:
            show_band = st.checkbox("Adjustable Band", value=False)
        with b_top2:
            band_pos = st.selectbox("Position", ["Top", "Bottom"], label_visibility="collapsed")

        b_cols = st.columns([1.2, 2.8], vertical_alignment="center")
        with b_cols[0]:
            band_color = st.color_picker("Band Color", value="#1D4ED8", key="band_picker", label_visibility="collapsed")
        with b_cols[1]:
            band_height_pct = st.slider("Height (%)", min_value=4, max_value=28, value=12)

        st.divider()
        show_border = st.checkbox("Show card border", value=True)
        uploaded_logo = st.file_uploader("Center Logo (PNG / JPG)", type=["png", "jpg", "jpeg"])
        logo_bytes = uploaded_logo.getvalue() if uploaded_logo else None

single_card = generate_card_image(
    payload=payload,
    card_format=card_format,
    fg_color=fg_color,
    bg_color=bg_color,
    card_bg=card_bg,
    title_text=title_text,
    subtitle_text=subtitle_text,
    logo_bytes=logo_bytes,
    show_border=show_border,
    show_band=show_band,
    band_color=band_color,
    band_height_pct=band_height_pct,
    band_pos=band_pos,
)
final_output = compose_sheet(single_card, card_format, sheet_mode)

with right_col:
    st.subheader("Preview")
    st.image(final_output, use_container_width=True)

    png_buf = io.BytesIO()
    final_output.save(png_buf, format="PNG", dpi=(300, 300))

    pdf_buf = io.BytesIO()
    final_output.save(pdf_buf, format="PDF", resolution=300.0)

    d1, d2 = st.columns(2)
    d1.download_button(
        "Download PNG (300 DPI)",
        data=png_buf.getvalue(),
        file_name="liillystudio_qr.png",
        mime="image/png",
        use_container_width=True,
    )
    d2.download_button(
        "Download Print-Ready PDF",
        data=pdf_buf.getvalue(),
        file_name="liillystudio_qr.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

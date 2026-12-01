import base64
import io
import json
import os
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
        max-width: 1120px;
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
    "Contact (vCard)": "BEGIN:VCARD\nVERSION:3.0\nN:;\nFN:\nEND:VCARD",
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
    return token, repo, path, branch


def _gh_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def load_presets_from_github() -> tuple[dict[str, str], str | None, str]:
    token, repo, path, branch = _github_config()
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
                return {str(k): str(v) for k, v in parsed.items()}, sha, f"Loaded from GitHub ({path})."
        if resp.status_code == 404:
            return dict(DEFAULT_PRESETS), None, f"Defaults loaded ({path} will be created on first save)."
        return dict(DEFAULT_PRESETS), None, f"GitHub load warning ({resp.status_code})."
    except Exception as exc:
        return dict(DEFAULT_PRESETS), None, f"GitHub load error: {exc}"


def save_presets_to_github(presets_dict: dict[str, str]) -> tuple[bool, str]:
    token, repo, path, branch = _github_config()
    if not token:
        return False, "GITHUB_TOKEN missing in Streamlit Secrets."

    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    sha = st.session_state.get("presets_file_sha")

    try:
        if not sha:
            get_resp = requests.get(url, headers=_gh_headers(token), params={"ref": branch}, timeout=8)
            if get_resp.status_code == 200:
                sha = get_resp.json().get("sha")

        content_bytes = json.dumps(presets_dict, indent=2, ensure_ascii=False).encode("utf-8")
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

if "preset_widget_ver" not in st.session_state:
    st.session_state.preset_widget_ver = 0
if "selected_preset" not in st.session_state:
    st.session_state.selected_preset = next(iter(st.session_state.presets.keys()))
if "link_input_val" not in st.session_state:
    st.session_state.link_input_val = st.session_state.presets.get(st.session_state.selected_preset, "")
if "vcard_data" not in st.session_state:
    st.session_state.vcard_data = {
        "fn": "",
        "ln": "",
        "org": "",
        "phone": "",
        "email": "",
        "url": "",
    }
if "sync_notice" not in st.session_state:
    st.session_state.sync_notice = ""
if "sync_ok" not in st.session_state:
    st.session_state.sync_ok = True


@st.dialog("Add Preset")
def add_preset_dialog():
    name = st.text_input("Name (e.g., Google Reviews, LinkedIn):", placeholder="")
    base_url = st.text_input("Base URL (with example if needed):", value="https://")
    if st.button("Save", type="primary"):
        clean_name = name.strip()
        clean_url = base_url.strip()
        if clean_name:
            st.session_state.presets[clean_name] = clean_url
            st.session_state.selected_preset = clean_name
            st.session_state.link_input_val = clean_url
            st.session_state.preset_widget_ver += 1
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
    org = st.text_input("Company / Brand:", value=vc.get("org", ""))
    c3, c4 = st.columns(2)
    phone = c3.text_input("Phone:", value=vc.get("phone", ""))
    email = c4.text_input("Email:", value=vc.get("email", ""))
    url = st.text_input("Website (optional):", value=vc.get("url", ""))

    if st.button("Save Contact", type="primary"):
        st.session_state.vcard_data = {
            "fn": fn.strip(),
            "ln": ln.strip(),
            "org": org.strip(),
            "phone": phone.strip(),
            "email": email.strip(),
            "url": url.strip(),
        }
        lines = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"N:{ln.strip()};{fn.strip()};;;",
            f"FN:{(fn.strip() + ' ' + ln.strip()).strip()}",
        ]
        if org.strip():
            lines.append(f"ORG:{org.strip()}")
        if phone.strip():
            lines.append(f"TEL;TYPE=CELL:{phone.strip()}")
        if email.strip():
            lines.append(f"EMAIL:{email.strip()}")
        if url.strip():
            lines.append(f"URL:{url.strip()}")
        lines.append("END:VCARD")
        vcard_str = "\n".join(lines)
        st.session_state.link_input_val = vcard_str
        st.session_state.presets["Contact (vCard)"] = vcard_str
        ok, msg = save_presets_to_github(st.session_state.presets)
        st.session_state.sync_ok = ok
        st.session_state.sync_notice = msg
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


def _contrasting_text_color(hex_color: str) -> str:
    h = (hex_color or "#000000").lstrip("#")
    if len(h) != 6:
        return "#FFFFFF"
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
        return "#111111" if luminance > 0.6 else "#FFFFFF"
    except Exception:
        return "#FFFFFF"


def build_qr_payload(preset_name: str, raw_link: str) -> str:
    val = (raw_link or "").strip()
    if preset_name == "Contact (vCard)":
        return val if val.startswith("BEGIN:VCARD") else "BEGIN:VCARD\nVERSION:3.0\nFN:Contact\nEND:VCARD"
    if preset_name == "Phone Call":
        return val if val.startswith("tel:") else (f"tel:{val}" if val else "tel:")
    if preset_name == "Google Maps" and val and not val.startswith(("http://", "https://")):
        return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(val)}"
    if val and not val.startswith(("http://", "https://", "tel:", "mailto:")):
        val = "https://" + val
    return val or "https://liillystudio.com"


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

    band_px = int(card_h * (max(4, min(35, band_height_pct)) / 100.0)) if show_band else 0
    if show_band and band_px > 0:
        if band_pos == "Top":
            draw.rectangle([0, 0, card_w, band_px], fill=band_color)
            inner_top = band_px + 20
            inner_bottom = card_h - margin - 20
        else:
            band_top = card_h - band_px
            draw.rectangle([0, band_top, card_w, card_h], fill=band_color)
            inner_top = margin + 20
            inner_bottom = band_top - 20
    else:
        inner_top = margin + 22
        inner_bottom = card_h - margin - 22

    if show_border:
        draw.rectangle(
            [margin, margin, card_w - margin, card_h - margin],
            outline=fg_color,
            width=4 if is_landscape else 5,
        )

    title_clean = (title_text or "").strip()
    sub_clean = (subtitle_text or "").strip()

    title_size = 44 if is_landscape else 82
    sub_size = 34 if is_landscape else 56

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

    top_zone_h = (title_h + 24) if title_clean else 12
    bottom_zone_h = (sub_h + 24) if sub_clean else 12

    avail_h = max(120, (inner_bottom - inner_top) - top_zone_h - bottom_zone_h)
    avail_w = max(120, (card_w - margin * 2) - 60)
    qr_target = max(120, min(avail_w, avail_h))

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=18,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color=fg_color, back_color=bg_color).convert("RGBA")
    qr_img = qr_img.resize((qr_target, qr_target), Image.Resampling.NEAREST)

    if logo_bytes:
        try:
            logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
            logo_max = int(qr_target * 0.22)
            logo.thumbnail((logo_max, logo_max), Image.Resampling.LANCZOS)
            pad = 10 if is_landscape else 14
            badge = Image.new("RGBA", (logo.width + pad * 2, logo.height + pad * 2), bg_color)
            badge.paste(logo, (pad, pad), logo)
            qr_img.paste(badge, ((qr_target - badge.width) // 2, (qr_target - badge.height) // 2), badge)
        except Exception:
            pass

    qr_x = (card_w - qr_target) // 2
    qr_y = inner_top + top_zone_h + (avail_h - qr_target) // 2

    if title_clean and font_title:
        tb = draw.textbbox((0, 0), title_clean, font=font_title)
        tw = tb[2] - tb[0]
        ty = inner_top + max(0, (top_zone_h - title_h) // 2) - tb[1]
        draw.text(((card_w - tw) // 2, ty), title_clean, fill=fg_color, font=font_title)

    card.paste(qr_img.convert("RGB"), (qr_x, qr_y))

    if sub_clean and font_sub:
        sb = draw.textbbox((0, 0), sub_clean, font=font_sub)
        sw = sb[2] - sb[0]
        bottom_slot_top = inner_bottom - bottom_zone_h
        sy = bottom_slot_top + max(0, (bottom_zone_h - sub_h) // 2) - sb[1]
        draw.text(((card_w - sw) // 2, sy), sub_clean, fill=fg_color, font=font_sub)

    if show_band and band_px > 0 and title_clean and band_pos == "Top" and band_px >= title_h + 18:
        band_font = load_font(max(24, min(title_size, band_px - 18)), bold=True)
        bb = draw.textbbox((0, 0), title_clean, font=band_font)
        bw = bb[2] - bb[0]
        bh = bb[3] - bb[1]
        by = (band_px - bh) // 2 - bb[1]
        draw.rectangle([0, 0, card_w, band_px], fill=band_color)
        draw.text(((card_w - bw) // 2, by), title_clean, fill=_contrasting_text_color(band_color), font=band_font)
        # Recompute QR slot cleanly below the top band when Top Title is rendered inside the band
        avail_h_band = max(120, (inner_bottom - inner_top) - bottom_zone_h)
        qr_target_band = max(120, min(avail_w, avail_h_band))
        qr_resized = qr_img.resize((qr_target_band, qr_target_band), Image.Resampling.NEAREST)
        card.paste(Image.new("RGB", (card_w - margin * 2, max(1, inner_bottom - inner_top)), card_bg), (margin, inner_top))
        if show_border:
            draw.rectangle(
                [margin, margin, card_w - margin, card_h - margin],
                outline=fg_color,
                width=4 if is_landscape else 5,
            )
        qr_x_b = (card_w - qr_target_band) // 2
        qr_y_b = inner_top + (avail_h_band - qr_target_band) // 2
        card.paste(qr_resized.convert("RGB"), (qr_x_b, qr_y_b))
        if sub_clean and font_sub:
            sb = draw.textbbox((0, 0), sub_clean, font=font_sub)
            sw = sb[2] - sb[0]
            bottom_slot_top = inner_bottom - bottom_zone_h
            sy = bottom_slot_top + max(0, (bottom_zone_h - sub_h) // 2) - sb[1]
            draw.text(((card_w - sw) // 2, sy), sub_clean, fill=fg_color, font=font_sub)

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
            draw.rectangle([x, y, x + new_w, y + new_h], outline="#BBBBBB", width=2)

    return sheet


def single_color_row(label: str, default_hex: str, key: str) -> str:
    c_lbl, c_box = st.columns([4, 1], vertical_alignment="center")
    with c_lbl:
        st.markdown(f"**{label}**")
    with c_box:
        return st.color_picker(label, value=default_hex, key=key, label_visibility="collapsed")


st.title("LiillyStudio QR")
st.caption("Custom QR codes & printable cards")

left_col, right_col = st.columns([1.15, 0.85], gap="large")

with left_col:
    st.subheader("1. Platform & Link")

    preset_names = list(st.session_state.presets.keys())
    if not preset_names:
        st.session_state.presets = dict(DEFAULT_PRESETS)
        preset_names = list(st.session_state.presets.keys())
    if st.session_state.selected_preset not in preset_names:
        st.session_state.selected_preset = preset_names[0]

    select_key = f"preset_select_{st.session_state.preset_widget_ver}"

    p_cols = st.columns([2.4, 0.8, 0.8], vertical_alignment="bottom")
    with p_cols[0]:
        current_preset = st.selectbox(
            "Preset:",
            preset_names,
            index=preset_names.index(st.session_state.selected_preset),
            key=select_key,
        )
        if current_preset != st.session_state.selected_preset:
            st.session_state.selected_preset = current_preset
            st.session_state.link_input_val = st.session_state.presets.get(current_preset, "")
            st.rerun()

    with p_cols[1]:
        if st.button("+ Add", use_container_width=True):
            add_preset_dialog()

    with p_cols[2]:
        if st.button("Delete", use_container_width=True):
            if len(st.session_state.presets) > 1 and current_preset in st.session_state.presets:
                del st.session_state.presets[current_preset]
                next_preset = next(iter(st.session_state.presets.keys()))
                st.session_state.selected_preset = next_preset
                st.session_state.link_input_val = st.session_state.presets[next_preset]
                st.session_state.preset_widget_ver += 1
                ok, msg = save_presets_to_github(st.session_state.presets)
                st.session_state.sync_ok = ok
                st.session_state.sync_notice = msg
                st.rerun()

    if st.session_state.sync_notice and not st.session_state.sync_ok:
        st.error(st.session_state.sync_notice)

    if current_preset == "Contact (vCard)":
        vc_cols = st.columns([3.0, 1.0], vertical_alignment="bottom")
        with vc_cols[0]:
            st.text_input(
                "Link / Text:",
                value=st.session_state.link_input_val.replace("\n", " | "),
                disabled=True,
            )
        with vc_cols[1]:
            if st.button("vCard Form...", use_container_width=True):
                vcard_form_dialog()
        link_val = st.session_state.link_input_val
    else:
        link_val = st.text_input(
            "Link / Text:",
            value=st.session_state.link_input_val,
            key=f"link_text_box_{st.session_state.preset_widget_ver}_{current_preset}",
        )
        st.session_state.link_input_val = link_val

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
            band_height_pct = st.slider("Height (%)", min_value=4, max_value=35, value=12)

        st.divider()
        show_border = st.checkbox("Show card border", value=True)
        uploaded_logo = st.file_uploader("Center Logo (PNG / JPG)", type=["png", "jpg", "jpeg"])
        logo_bytes = uploaded_logo.getvalue() if uploaded_logo else None

payload = build_qr_payload(current_preset, link_val)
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

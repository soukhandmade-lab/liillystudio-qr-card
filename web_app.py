import io
import os
import urllib.parse
import qrcode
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
    /* Single thick color square */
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
    "Contact Card (vCard)": "",
}

if "presets" not in st.session_state:
    st.session_state.presets = dict(DEFAULT_PRESETS)
if "selected_preset" not in st.session_state:
    st.session_state.selected_preset = "Website / Link"
if "link_input_val" not in st.session_state:
    st.session_state.link_input_val = st.session_state.presets["Website / Link"]


def _on_preset_change():
    chosen = st.session_state.preset_select
    st.session_state.selected_preset = chosen
    st.session_state.link_input_val = st.session_state.presets.get(chosen, "")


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
            st.session_state.preset_select = clean_name
            st.session_state.link_input_val = clean_url
            st.rerun()
        else:
            st.warning("Please enter a preset name.")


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


def build_qr_payload(preset_name: str, raw_link: str, vcard_fields: dict) -> str:
    val = raw_link.strip()
    if preset_name == "Contact Card (vCard)":
        fn = vcard_fields.get("fn", "").strip()
        ln = vcard_fields.get("ln", "").strip()
        org = vcard_fields.get("org", "").strip()
        phone = vcard_fields.get("phone", "").strip()
        email = vcard_fields.get("email", "").strip()
        web = vcard_fields.get("url", "").strip()
        lines = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"N:{ln};{fn};;;",
            f"FN:{(fn + ' ' + ln).strip()}",
        ]
        if org:
            lines.append(f"ORG:{org}")
        if phone:
            lines.append(f"TEL;TYPE=CELL:{phone}")
        if email:
            lines.append(f"EMAIL:{email}")
        if web:
            lines.append(f"URL:{web}")
        lines.append("END:VCARD")
        return "\n".join(lines)

    if preset_name == "Phone Call":
        if val.startswith("tel:"):
            return val
        return f"tel:{val}" if val else "tel:"

    if preset_name == "Google Maps" and val and not val.startswith(("http://", "https://")):
        return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(val)}"

    if val and not val.startswith(("http://", "https://", "tel:", "mailto:")):
        val = "https://" + val

    return val or "https://liillystudio.com"


def generate_single_card(
    payload: str,
    fg_color: str,
    bg_color: str,
    card_bg: str,
    title_text: str,
    subtitle_text: str,
    logo_bytes: bytes | None,
    show_border: bool,
) -> Image.Image:
    card_w, card_h = 900, 1200
    card = Image.new("RGB", (card_w, card_h), card_bg)
    draw = ImageDraw.Draw(card)

    if show_border:
        margin = 36
        draw.rectangle(
            [margin, margin, card_w - margin, card_h - margin],
            outline=fg_color,
            width=5,
        )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=18,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color=fg_color, back_color=bg_color).convert("RGBA")

    qr_target = 600
    qr_img = qr_img.resize((qr_target, qr_target), Image.Resampling.NEAREST)

    if logo_bytes:
        try:
            logo = Image.open(io.BytesIO(logo_bytes)).convert("RGBA")
            logo_max = int(qr_target * 0.22)
            logo.thumbnail((logo_max, logo_max), Image.Resampling.LANCZOS)
            pad = 14
            badge = Image.new(
                "RGBA",
                (logo.width + pad * 2, logo.height + pad * 2),
                bg_color,
            )
            badge.paste(logo, (pad, pad), logo)
            pos = ((qr_target - badge.width) // 2, (qr_target - badge.height) // 2)
            qr_img.paste(badge, pos, badge)
        except Exception:
            pass

    qr_x = (card_w - qr_target) // 2
    qr_y = 260 if title_text.strip() else 280
    card.paste(qr_img.convert("RGB"), (qr_x, qr_y))

    if title_text.strip():
        font_title = load_font(82, bold=True)
        bbox = draw.textbbox((0, 0), title_text.strip(), font=font_title)
        tw = bbox[2] - bbox[0]
        draw.text(((card_w - tw) // 2, 110), title_text.strip(), fill=fg_color, font=font_title)

    if subtitle_text.strip():
        font_sub = load_font(56, bold=True)
        bbox = draw.textbbox((0, 0), subtitle_text.strip(), font=font_sub)
        sw = bbox[2] - bbox[0]
        draw.text(
            ((card_w - sw) // 2, qr_y + qr_target + 75),
            subtitle_text.strip(),
            fill=fg_color,
            font=font_sub,
        )

    return card


LAYOUT_SPECS = {
    "Single Card (High-Res)": None,
    "A4 — 4 Cards / Sheet (2x2)": (2480, 3508, 2, 2, 80),
    "A4 — 8 Cards / Sheet (2x4)": (2480, 3508, 2, 4, 55),
    "A5 — 2 Cards / Sheet (1x2)": (1748, 2480, 1, 2, 70),
    "US Letter — 4 Cards / Sheet (2x2)": (2550, 3300, 2, 2, 80),
}


def compose_sheet(card: Image.Image, layout_mode: str) -> Image.Image:
    spec = LAYOUT_SPECS.get(layout_mode)
    if spec is None:
        return card

    page_w, page_h, cols, rows, pad = spec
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
    st.subheader("1. Preset & Link")

    preset_names = list(st.session_state.presets.keys())
    if st.session_state.selected_preset not in preset_names:
        st.session_state.selected_preset = preset_names[0] if preset_names else "Website / Link"
        if not st.session_state.presets:
            st.session_state.presets = {"Website / Link": "https://"}
            preset_names = ["Website / Link"]
            st.session_state.selected_preset = "Website / Link"

    p_cols = st.columns([2.4, 0.8, 0.8], vertical_alignment="bottom")
    with p_cols[0]:
        current_preset = st.selectbox(
            "Preset:",
            preset_names,
            index=preset_names.index(st.session_state.selected_preset),
            key="preset_select",
            on_change=_on_preset_change,
        )
    with p_cols[1]:
        if st.button("+ Add", use_container_width=True):
            add_preset_dialog()
    with p_cols[2]:
        if st.button("Delete", use_container_width=True):
            if len(st.session_state.presets) > 1 and current_preset in st.session_state.presets:
                del st.session_state.presets[current_preset]
                next_preset = next(iter(st.session_state.presets.keys()))
                st.session_state.selected_preset = next_preset
                st.session_state.preset_select = next_preset
                st.session_state.link_input_val = st.session_state.presets[next_preset]
                st.rerun()

    vcard_fields = {}
    if current_preset == "Contact Card (vCard)":
        c1, c2 = st.columns(2)
        vcard_fields["fn"] = c1.text_input("First Name", placeholder="Ikram")
        vcard_fields["ln"] = c2.text_input("Last Name", placeholder="Studio")
        vcard_fields["org"] = st.text_input("Business / Brand", placeholder="LiillyStudio")
        c3, c4 = st.columns(2)
        vcard_fields["phone"] = c3.text_input("Phone", placeholder="+1 555 123 4567")
        vcard_fields["email"] = c4.text_input("Email", placeholder="hello@liillystudio.com")
        vcard_fields["url"] = st.text_input("Website (optional)", placeholder="https://liillystudio.com")
        link_val = ""
    else:
        link_val = st.text_input(
            "Link / Text:",
            value=st.session_state.link_input_val,
            key="link_text_box",
        )
        st.session_state.link_input_val = link_val

    st.subheader("2. Card Text & Print Layout")
    t1, t2 = st.columns(2)
    title_text = t1.text_input("Top Title", value="SCAN ME")
    subtitle_text = t2.text_input("Bottom Label", value="@liillystudio")

    layout_mode = st.selectbox("Print Layout", list(LAYOUT_SPECS.keys()))

    with st.expander("Colors, Logo & Border", expanded=True):
        fg_color = single_color_row("QR & Text Color", "#000000", "fg_picker")
        bg_color = single_color_row("QR Background", "#FFFFFF", "qrbg_picker")
        card_bg = single_color_row("Card Background", "#FFFFFF", "cardbg_picker")
        st.divider()
        show_border = st.checkbox("Show card border", value=True)
        uploaded_logo = st.file_uploader("Center Logo (PNG / JPG)", type=["png", "jpg", "jpeg"])
        logo_bytes = uploaded_logo.getvalue() if uploaded_logo else None

payload = build_qr_payload(current_preset, link_val, vcard_fields)
single_card = generate_single_card(
    payload=payload,
    fg_color=fg_color,
    bg_color=bg_color,
    card_bg=card_bg,
    title_text=title_text,
    subtitle_text=subtitle_text,
    logo_bytes=logo_bytes,
    show_border=show_border,
)
final_output = compose_sheet(single_card, layout_mode)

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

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
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1120px;
    }
    /* Thick color picker square */
    div[data-testid="stColorPicker"] > div {
        width: 56px !important;
        height: 48px !important;
    }
    div[data-testid="stColorPicker"] button,
    div[data-testid="stColorPicker"] > div > div {
        width: 56px !important;
        height: 48px !important;
        border: 3px solid #333333 !important;
        border-radius: 8px !important;
    }
    /* Thick palette buttons */
    div.stButton > button {
        border: 3px solid #444444 !important;
        border-radius: 8px !important;
        height: 46px !important;
        min-height: 46px !important;
        padding: 0 !important;
        font-weight: 800 !important;
        font-size: 16px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

SWATCHES = [
    ("Black", "#000000", "#FFFFFF"),
    ("Charcoal", "#333333", "#FFFFFF"),
    ("Dark Navy", "#1F4E79", "#FFFFFF"),
    ("Royal Blue", "#2E75B6", "#FFFFFF"),
    ("Teal", "#2B7A78", "#FFFFFF"),
    ("Forest Green", "#375623", "#FFFFFF"),
    ("Burgundy", "#833C0C", "#FFFFFF"),
    ("Plum", "#5B2C6F", "#FFFFFF"),
    ("White", "#FFFFFF", "#000000"),
    ("Soft Cream", "#FAF8F5", "#000000"),
    ("Blush", "#FDF2F2", "#000000"),
    ("Sky Tint", "#F0F6FC", "#000000"),
]


def _style_swatch_button(key: str, bg_hex: str, text_hex: str, selected: bool):
    border_col = "#E53935" if selected else "#444444"
    border_w = "4px" if selected else "2.5px"
    st.markdown(
        f"""
        <style>
        .st-key-{key} button {{
            background-color: {bg_hex} !important;
            color: {text_hex} !important;
            border: {border_w} solid {border_col} !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_word_palette(label: str, default_hex: str, key_prefix: str) -> str:
    state_key = f"{key_prefix}_active_hex"
    if state_key not in st.session_state:
        st.session_state[state_key] = default_hex

    current_hex = st.session_state[state_key]
    st.markdown(f"**{label}** — `{current_hex}`")

    # Row 1: 6 color buttons
    cols1 = st.columns(6, gap="small")
    for i in range(6):
        name, hex_val, txt_col = SWATCHES[i]
        b_key = f"{key_prefix}_sw_{i}"
        is_sel = current_hex.upper() == hex_val.upper()
        _style_swatch_button(b_key, hex_val, txt_col, is_sel)
        with cols1[i]:
            if st.button("●" if is_sel else " ", key=b_key, help=name, use_container_width=True):
                st.session_state[state_key] = hex_val
                current_hex = hex_val

    # Row 2: 6 color buttons + 1 custom color picker
    cols2 = st.columns(7, gap="small")
    for i in range(6, 12):
        name, hex_val, txt_col = SWATCHES[i]
        b_key = f"{key_prefix}_sw_{i}"
        is_sel = current_hex.upper() == hex_val.upper()
        _style_swatch_button(b_key, hex_val, txt_col, is_sel)
        with cols2[i - 6]:
            if st.button("●" if is_sel else " ", key=b_key, help=name, use_container_width=True):
                st.session_state[state_key] = hex_val
                current_hex = hex_val

    with cols2[6]:
        picked = st.color_picker(
            f"Custom {label}",
            value=current_hex,
            key=f"{key_prefix}_picker",
            label_visibility="collapsed",
        )
        if picked.upper() != current_hex.upper():
            st.session_state[state_key] = picked
            current_hex = picked

    return current_hex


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


def build_qr_payload(qr_type: str, inputs: dict) -> str:
    if qr_type == "Website / Link":
        url = inputs.get("url", "").strip()
        if url and not url.startswith(("http://", "https://")):
            url = "https://" + url
        return url or "https://liillystudio.com"

    if qr_type == "Instagram":
        handle = inputs.get("handle", "").strip().lstrip("@")
        return f"https://instagram.com/{handle}" if handle else "https://instagram.com"

    if qr_type == "Facebook":
        handle = inputs.get("handle", "").strip().lstrip("@")
        return f"https://facebook.com/{handle}" if handle else "https://facebook.com"

    if qr_type == "TikTok":
        handle = inputs.get("handle", "").strip().lstrip("@")
        return f"https://tiktok.com/@{handle}" if handle else "https://tiktok.com"

    if qr_type == "Google Maps":
        query = inputs.get("maps", "").strip()
        if query.startswith(("http://", "https://")):
            return query
        return (
            f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(query)}"
            if query
            else "https://maps.google.com"
        )

    if qr_type == "WhatsApp":
        phone = "".join(ch for ch in inputs.get("phone", "") if ch.isdigit())
        msg = inputs.get("wa_msg", "").strip()
        base = f"https://wa.me/{phone}" if phone else "https://wa.me/"
        return f"{base}?text={urllib.parse.quote(msg)}" if msg else base

    if qr_type == "Phone Call":
        phone = inputs.get("phone", "").strip()
        return f"tel:{phone}" if phone else "tel:"

    if qr_type == "Contact Card (vCard)":
        fn = inputs.get("fn", "").strip()
        ln = inputs.get("ln", "").strip()
        org = inputs.get("org", "").strip()
        phone = inputs.get("phone", "").strip()
        email = inputs.get("email", "").strip()
        web = inputs.get("url", "").strip()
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

    return "https://liillystudio.com"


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


def compose_sheet(card: Image.Image, layout_mode: str) -> Image.Image:
    if layout_mode == "Single Card":
        return card

    if layout_mode.startswith("A4"):
        page_w, page_h = 2480, 3508
    else:
        page_w, page_h = 1748, 2480

    cols, rows = (2, 2) if "4 per Page" in layout_mode else (1, 2)
    sheet = Image.new("RGB", (page_w, page_h), "#FFFFFF")
    draw = ImageDraw.Draw(sheet)

    cell_w = page_w // cols
    cell_h = page_h // rows
    pad = 80

    scale = min((cell_w - pad * 2) / card.width, (cell_h - pad * 2) / card.height)
    new_w = int(card.width * scale)
    new_h = int(card.height * scale)
    resized_card = card.resize((new_w, new_h), Image.Resampling.LANCZOS)

    for r in range(rows):
        for c in range(cols):
            x = c * cell_w + (cell_w - new_w) // 2
            y = r * cell_h + (cell_h - new_h) // 2
            sheet.paste(resized_card, (x, y))
            draw.rectangle([x, y, x + new_w, y + new_h], outline="#CCCCCC", width=2)

    return sheet


st.title("LiillyStudio QR")
st.caption("Custom QR codes & printable cards")

left_col, right_col = st.columns([1.15, 0.85], gap="large")

with left_col:
    st.subheader("1. Content")
    qr_type = st.selectbox(
        "QR Type",
        [
            "Website / Link",
            "Instagram",
            "Facebook",
            "TikTok",
            "WhatsApp",
            "Google Maps",
            "Phone Call",
            "Contact Card (vCard)",
        ],
    )

    inputs = {}
    if qr_type == "Website / Link":
        inputs["url"] = st.text_input("Website URL", placeholder="https://liillystudio.com")
    elif qr_type in ("Instagram", "Facebook", "TikTok"):
        inputs["handle"] = st.text_input("Username", placeholder="@liillystudio")
    elif qr_type == "WhatsApp":
        inputs["phone"] = st.text_input("Phone (with country code)", placeholder="15551234567")
        inputs["wa_msg"] = st.text_input("Pre-filled message (optional)", placeholder="Hello!")
    elif qr_type == "Google Maps":
        inputs["maps"] = st.text_input("Address or Google Maps link", placeholder="123 Main St")
    elif qr_type == "Phone Call":
        inputs["phone"] = st.text_input("Phone Number", placeholder="+1 555 123 4567")
    elif qr_type == "Contact Card (vCard)":
        c1, c2 = st.columns(2)
        inputs["fn"] = c1.text_input("First Name", placeholder="Ikram")
        inputs["ln"] = c2.text_input("Last Name", placeholder="Studio")
        inputs["org"] = st.text_input("Business / Brand", placeholder="LiillyStudio")
        c3, c4 = st.columns(2)
        inputs["phone"] = c3.text_input("Phone", placeholder="+1 555 123 4567")
        inputs["email"] = c4.text_input("Email", placeholder="hello@liillystudio.com")
        inputs["url"] = st.text_input("Website (optional)", placeholder="https://liillystudio.com")

    st.subheader("2. Card Text & Layout")
    t1, t2 = st.columns(2)
    title_text = t1.text_input("Top Title", value="SCAN ME")
    subtitle_text = t2.text_input("Bottom Label", value="@liillystudio")

    layout_mode = st.selectbox(
        "Print Layout",
        [
            "Single Card",
            "A4 — 4 per Page (2x2)",
            "A5 — 2 per Page",
        ],
    )

    with st.expander("Colors, Logo & Border", expanded=True):
        fg_color = render_word_palette("QR & Text Color", "#000000", "fg")
        st.divider()
        bg_color = render_word_palette("QR Background", "#FFFFFF", "qrbg")
        st.divider()
        card_bg = render_word_palette("Card Background", "#FFFFFF", "cardbg")
        st.divider()
        show_border = st.checkbox("Show card border", value=True)
        uploaded_logo = st.file_uploader("Center Logo (PNG / JPG)", type=["png", "jpg", "jpeg"])
        logo_bytes = uploaded_logo.getvalue() if uploaded_logo else None

payload = build_qr_payload(qr_type, inputs)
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

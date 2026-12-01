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
        max-width: 1140px;
    }
    div[data-testid="stColorPicker"] > div {
        width: 52px !important;
        height: 44px !important;
    }
    div[data-testid="stColorPicker"] button,
    div[data-testid="stColorPicker"] > div > div {
        width: 52px !important;
        height: 44px !important;
        border: 3px solid #2F2F2F !important;
        border-radius: 6px !important;
    }
    div.stButton > button {
        border-radius: 6px !important;
        border: 2.5px solid #4A4A4A !important;
        font-weight: 700 !important;
        min-height: 40px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Word "Standard Colors" row
WORD_STANDARD = [
    ("Dark Red", "#C00000", "#FFFFFF"),
    ("Red", "#FF0000", "#FFFFFF"),
    ("Orange", "#FFC000", "#000000"),
    ("Yellow", "#FFFF00", "#000000"),
    ("Light Green", "#92D050", "#000000"),
    ("Green", "#00B050", "#FFFFFF"),
    ("Light Blue", "#00B0F0", "#000000"),
    ("Blue", "#0070C0", "#FFFFFF"),
    ("Dark Blue", "#002060", "#FFFFFF"),
    ("Purple", "#7030A0", "#FFFFFF"),
]

# Quick essential neutrals & soft card tints
QUICK_BASICS = [
    ("Black", "#000000", "#FFFFFF"),
    ("Charcoal", "#333333", "#FFFFFF"),
    ("White", "#FFFFFF", "#000000"),
    ("Cream", "#FAF8F5", "#000000"),
    ("Blush", "#FDF2F2", "#000000"),
    ("Sky Tint", "#F0F6FC", "#000000"),
]


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.strip().lstrip("#")
    if len(h) != 6:
        return (0, 0, 0)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (0, 0, 0)


def _style_box(key: str, bg_hex: str, fg_hex: str, selected: bool):
    border_col = "#0070C0" if selected else "#3B3B3B"
    border_w = "4px" if selected else "2.5px"
    st.markdown(
        f"""
        <style>
        .st-key-{key} button {{
            background-color: {bg_hex} !important;
            color: {fg_hex} !important;
            border: {border_w} solid {border_col} !important;
            padding: 0 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_word_color_control(label: str, default_hex: str, key_prefix: str) -> str:
    val_key = f"{key_prefix}_color_val"
    open_key = f"{key_prefix}_palette_open"
    if val_key not in st.session_state:
        st.session_state[val_key] = default_hex
    if open_key not in st.session_state:
        st.session_state[open_key] = False

    current_hex = st.session_state[val_key]
    r_cur, g_cur, b_cur = _hex_to_rgb(current_hex)

    # Compact row: Label + Thick swatch preview + Palette button + Native picker
    row = st.columns([2.2, 0.75, 1.35, 0.75], gap="small")
    with row[0]:
        st.markdown(f"**{label}**")
        st.caption(f"{current_hex} · RGB({r_cur}, {g_cur}, {b_cur})")

    with row[1]:
        st.markdown(
            f'<div style="width:46px;height:44px;background:{current_hex};'
            f'border:3.5px solid #222222;border-radius:6px;margin-top:2px;"></div>',
            unsafe_allow_html=True,
        )

    with row[2]:
        if st.button(
            "Close" if st.session_state[open_key] else "Word Palette",
            key=f"{key_prefix}_toggle",
            use_container_width=True,
        ):
            st.session_state[open_key] = not st.session_state[open_key]
            st.rerun()

    with row[3]:
        picked = st.color_picker(
            label,
            value=current_hex,
            key=f"{key_prefix}_native",
            label_visibility="collapsed",
        )
        if picked.upper() != current_hex.upper():
            st.session_state[val_key] = picked.upper()
            current_hex = st.session_state[val_key]

    if st.session_state[open_key]:
        with st.container(border=True):
            tab_std, tab_custom = st.tabs(["Standard", "Personnalisées (RVB)"])

            with tab_std:
                st.caption("Basics & Card Tints")
                b_cols = st.columns(6, gap="small")
                for idx, (name, hx, tx) in enumerate(QUICK_BASICS):
                    k = f"{key_prefix}_qb_{idx}"
                    is_sel = current_hex.upper() == hx.upper()
                    _style_box(k, hx, tx, is_sel)
                    with b_cols[idx]:
                        if st.button("✓" if is_sel else " ", key=k, help=name, use_container_width=True):
                            st.session_state[val_key] = hx.upper()
                            st.rerun()

                st.caption("Word Standard Colors")
                s_cols = st.columns(10, gap="small")
                for idx, (name, hx, tx) in enumerate(WORD_STANDARD):
                    k = f"{key_prefix}_ws_{idx}"
                    is_sel = current_hex.upper() == hx.upper()
                    _style_box(k, hx, tx, is_sel)
                    with s_cols[idx]:
                        if st.button("✓" if is_sel else " ", key=k, help=name, use_container_width=True):
                            st.session_state[val_key] = hx.upper()
                            st.rerun()

            with tab_custom:
                rgb_cols = st.columns([1, 1, 1, 1.3], gap="small")
                with rgb_cols[0]:
                    r_in = st.number_input("Rouge", min_value=0, max_value=255, value=r_cur, key=f"{key_prefix}_r")
                with rgb_cols[1]:
                    g_in = st.number_input("Vert", min_value=0, max_value=255, value=g_cur, key=f"{key_prefix}_g")
                with rgb_cols[2]:
                    b_in = st.number_input("Bleu", min_value=0, max_value=255, value=b_cur, key=f"{key_prefix}_b")
                new_hex = _rgb_to_hex(int(r_in), int(g_in), int(b_in))
                with rgb_cols[3]:
                    st.markdown(
                        f'<div style="display:flex;gap:8px;align-items:center;margin-top:24px;">'
                        f'<div style="text-align:center;">'
                        f'<div style="width:36px;height:36px;background:{new_hex};border:3px solid #222;border-radius:5px;"></div>'
                        f'<span style="font-size:11px;">Nouvelle</span></div>'
                        f'<div style="text-align:center;">'
                        f'<div style="width:36px;height:36px;background:{current_hex};border:3px solid #222;border-radius:5px;"></div>'
                        f'<span style="font-size:11px;">Actuelle</span></div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                if st.button("OK", key=f"{key_prefix}_rgb_ok"):
                    st.session_state[val_key] = new_hex
                    st.session_state[open_key] = False
                    st.rerun()

    return st.session_state[val_key]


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

    st.subheader("2. Card Text & Print Layout")
    t1, t2 = st.columns(2)
    title_text = t1.text_input("Top Title", value="SCAN ME")
    subtitle_text = t2.text_input("Bottom Label", value="@liillystudio")

    layout_mode = st.selectbox("Print Layout", list(LAYOUT_SPECS.keys()))

    with st.expander("Colors, Logo & Border", expanded=True):
        fg_color = render_word_color_control("QR & Text Color", "#000000", "fg")
        st.divider()
        bg_color = render_word_color_control("QR Background", "#FFFFFF", "qrbg")
        st.divider()
        card_bg = render_word_color_control("Card Background", "#FFFFFF", "cardbg")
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

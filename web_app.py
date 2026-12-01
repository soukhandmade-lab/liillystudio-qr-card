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

QR_TYPES = [
    "Website / Link",
    "Instagram",
    "Facebook",
    "TikTok",
    "WhatsApp",
    "Google Maps",
    "Phone Call",
    "Contact Card (vCard)",
]

if "qr_entries" not in st.session_state:
    st.session_state.qr_entries = []
if "selected_entry_idx" not in st.session_state:
    st.session_state.selected_entry_idx = None
if "form_version" not in st.session_state:
    st.session_state.form_version = 0


def _fk(name: str) -> str:
    return f"v{st.session_state.form_version}_{name}"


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


def compose_sheet(current_card: Image.Image, saved_cards: list[Image.Image], layout_mode: str) -> Image.Image:
    spec = LAYOUT_SPECS.get(layout_mode)
    if spec is None:
        return saved_cards[-1] if saved_cards else current_card

    page_w, page_h, cols, rows, pad = spec
    sheet = Image.new("RGB", (page_w, page_h), "#FFFFFF")
    draw = ImageDraw.Draw(sheet)

    cell_w = page_w // cols
    cell_h = page_h // rows
    total_slots = cols * rows

    cards_to_place = list(saved_cards[:total_slots])
    while len(cards_to_place) < total_slots:
        cards_to_place.append(current_card)

    idx = 0
    for r in range(rows):
        for c in range(cols):
            card_item = cards_to_place[idx]
            idx += 1
            scale = min((cell_w - pad * 2) / card_item.width, (cell_h - pad * 2) / card_item.height)
            new_w = max(1, int(card_item.width * scale))
            new_h = max(1, int(card_item.height * scale))
            resized_card = card_item.resize((new_w, new_h), Image.Resampling.LANCZOS)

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
    hdr_cols = st.columns([2.2, 0.9, 0.9], vertical_alignment="center")
    with hdr_cols[0]:
        st.subheader("1. Content")
    with hdr_cols[1]:
        add_clicked = st.button("Add", use_container_width=True)
    with hdr_cols[2]:
        delete_clicked = st.button("Delete", use_container_width=True)

    qr_type = st.selectbox("QR Type", QR_TYPES, key=_fk("qr_type"))

    inputs = {}
    if qr_type == "Website / Link":
        inputs["url"] = st.text_input(
            "Website URL",
            placeholder="https://liillystudio.com",
            key=_fk("url"),
        )
    elif qr_type in ("Instagram", "Facebook", "TikTok"):
        inputs["handle"] = st.text_input(
            "Username / Link",
            placeholder="@liillystudio",
            key=_fk("handle"),
        )
    elif qr_type == "WhatsApp":
        inputs["phone"] = st.text_input(
            "Phone (with country code)",
            placeholder="15551234567",
            key=_fk("wa_phone"),
        )
        inputs["wa_msg"] = st.text_input(
            "Pre-filled message (optional)",
            placeholder="Hello!",
            key=_fk("wa_msg"),
        )
    elif qr_type == "Google Maps":
        inputs["maps"] = st.text_input(
            "Address or Google Maps link",
            placeholder="123 Main St",
            key=_fk("maps"),
        )
    elif qr_type == "Phone Call":
        inputs["phone"] = st.text_input(
            "Phone Number",
            placeholder="+1 555 123 4567",
            key=_fk("phone"),
        )
    elif qr_type == "Contact Card (vCard)":
        c1, c2 = st.columns(2)
        inputs["fn"] = c1.text_input("First Name", placeholder="Ikram", key=_fk("fn"))
        inputs["ln"] = c2.text_input("Last Name", placeholder="Studio", key=_fk("ln"))
        inputs["org"] = st.text_input("Business / Brand", placeholder="LiillyStudio", key=_fk("org"))
        c3, c4 = st.columns(2)
        inputs["phone"] = c3.text_input("Phone", placeholder="+1 555 123 4567", key=_fk("vc_phone"))
        inputs["email"] = c4.text_input("Email", placeholder="hello@liillystudio.com", key=_fk("email"))
        inputs["url"] = st.text_input("Website (optional)", placeholder="https://liillystudio.com", key=_fk("vc_url"))

    st.subheader("2. Card Text & Print Layout")
    t1, t2 = st.columns(2)
    title_text = t1.text_input("Top Title", value="SCAN ME", key=_fk("title_text"))
    subtitle_text = t2.text_input("Bottom Label", value="@liillystudio", key=_fk("subtitle_text"))

    layout_mode = st.selectbox("Print Layout", list(LAYOUT_SPECS.keys()), key=_fk("layout_mode"))

    with st.expander("Colors, Logo & Border", expanded=True):
        fg_color = single_color_row("QR & Text Color", "#000000", _fk("fg_picker"))
        bg_color = single_color_row("QR Background", "#FFFFFF", _fk("qrbg_picker"))
        card_bg = single_color_row("Card Background", "#FFFFFF", _fk("cardbg_picker"))
        st.divider()
        show_border = st.checkbox("Show card border", value=True, key=_fk("show_border"))
        uploaded_logo = st.file_uploader(
            "Center Logo (PNG / JPG)",
            type=["png", "jpg", "jpeg"],
            key=_fk("logo"),
        )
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

if add_clicked:
    new_entry = {
        "qr_type": qr_type,
        "link": payload,
        "title": title_text,
        "subtitle": subtitle_text,
        "image": single_card.copy(),
    }
    st.session_state.qr_entries.append(new_entry)
    st.session_state.selected_entry_idx = len(st.session_state.qr_entries) - 1
    st.session_state.form_version += 1
    st.rerun()

if delete_clicked:
    if st.session_state.qr_entries:
        idx_to_remove = st.session_state.selected_entry_idx
        if idx_to_remove is None or idx_to_remove >= len(st.session_state.qr_entries):
            idx_to_remove = len(st.session_state.qr_entries) - 1
        st.session_state.qr_entries.pop(idx_to_remove)
        if st.session_state.qr_entries:
            st.session_state.selected_entry_idx = min(idx_to_remove, len(st.session_state.qr_entries) - 1)
        else:
            st.session_state.selected_entry_idx = None
    st.session_state.form_version += 1
    st.rerun()

if st.session_state.qr_entries:
    with left_col:
        st.divider()
        st.markdown("**Added QR Codes & Links**")
        for i, item in enumerate(st.session_state.qr_entries):
            is_sel = i == st.session_state.selected_entry_idx
            prefix = "▶ " if is_sel else ""
            c_item, c_pick = st.columns([4.2, 0.8], vertical_alignment="center")
            with c_item:
                st.markdown(f"{prefix}**{i + 1}. {item['qr_type']}** — `{item['link']}`")
            with c_pick:
                if st.button("Select", key=f"sel_item_{i}", use_container_width=True):
                    st.session_state.selected_entry_idx = i
                    st.rerun()

saved_images = [e["image"] for e in st.session_state.qr_entries]
final_output = compose_sheet(single_card, saved_images, layout_mode)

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

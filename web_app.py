import io
import os
import streamlit as st
import qrcode
from PIL import Image, ImageDraw, ImageFont

st.set_page_config(page_title="QR Code & Printable Card Generator", layout="wide")

DEFAULT_PRESETS = {
    "Facebook": "https://www.facebook.com/",
    "Instagram": "https://www.instagram.com/",
    "Google Maps": "https://www.google.com/maps/search/?api=1&query=",
    "TikTok": "https://www.tiktok.com/@",
    "WhatsApp": "https://wa.me/15551234567",
    "Phone": "tel:+15551234567",
    "Contact (vCard)": "",
    "Website": "https://",
}

PRESET_HINTS = {
    "WhatsApp": "Example: https://wa.me/15551234567 (country code + phone number, no + or spaces)",
    "Phone": "Example: tel:+15551234567 (opens phone dialer when scanned)",
    "Contact (vCard)": "Fill in the contact fields below to generate a scannable vCard contact",
    "Instagram": "Example: https://www.instagram.com/yourhandle/",
    "Facebook": "Example: https://www.facebook.com/yourpage",
    "TikTok": "Example: https://www.tiktok.com/@yourhandle",
    "Google Maps": "Example: https://www.google.com/maps/search/?api=1&query=Your+Business+Name",
    "Website": "Example: https://www.yourwebsite.com",
}

CARD_FORMATS = {
    "Business Card (1000x600 px)": (1000, 600),
    "Table Tent / Flyer (1200x1600 px)": (1200, 1600),
    "Counter Square (1200x1200 px)": (1200, 1200),
}


def load_font(size, bold=False):
    candidates = (
        [
            "C:\\Windows\\Fonts\\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "C:\\Windows\\Fonts\\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_qr_image(data, size, fg_color, logo_img=None):
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color=fg_color, back_color="white").convert("RGBA")
    qr_resized = img.resize((size, size), Image.Resampling.NEAREST)

    if logo_img is not None:
        logo_max = int(size * 0.20)
        pad_bg = int(logo_max * 0.16)
        logo_fitted = logo_img.copy()
        logo_fitted.thumbnail((logo_max, logo_max), Image.Resampling.LANCZOS)

        box_w = logo_fitted.width + pad_bg * 2
        box_h = logo_fitted.height + pad_bg * 2
        badge_bg = Image.new("RGBA", (box_w, box_h), (255, 255, 255, 255))
        pos_x = (size - box_w) // 2
        pos_y = (size - box_h) // 2
        qr_resized.alpha_composite(badge_bg, (pos_x, pos_y))
        qr_resized.alpha_composite(
            logo_fitted,
            (pos_x + (box_w - logo_fitted.width) // 2, pos_y + (box_h - logo_fitted.height) // 2),
        )

    return qr_resized.convert("RGB")


def render_card(
    preset_name,
    data,
    format_name,
    title_text,
    subtitle_text,
    qr_color,
    card_bg,
    band_color,
    band_pct,
    band_pos,
    logo_img,
):
    w, h = CARD_FORMATS[format_name]
    band_h = int(h * (max(0, min(22, band_pct)) / 100.0))

    border_color = "#CBD5E1"
    text_dark = "#0F172A"
    text_muted = "#475569"

    card = Image.new("RGB", (w, h), "#F1F5F9")
    draw = ImageDraw.Draw(card)

    margin = int(min(w, h) * 0.05)
    draw.rounded_rectangle(
        [margin, margin, w - margin, h - margin],
        radius=28,
        fill=card_bg,
        outline=border_color,
        width=3,
    )

    top_offset = 0
    bottom_offset = 0
    if band_h > 0:
        if band_pos == "Top":
            draw.rectangle([margin + 2, margin + 2, w - margin - 2, margin + band_h], fill=band_color)
            top_offset = band_h
        else:
            draw.rectangle([margin + 2, h - margin - band_h, w - margin - 2, h - margin - 2], fill=band_color)
            bottom_offset = band_h

    badge_text = preset_name.upper()
    badge_font = load_font(max(16, int(min(w, h) * 0.024)), bold=True)
    title_font = load_font(max(28, int(min(w, h) * 0.045)), bold=True)
    sub_font = load_font(max(16, int(min(w, h) * 0.026)), bold=False)

    cursor_y = margin + top_offset + int(h * 0.03)

    b_bbox = draw.textbbox((0, 0), badge_text, font=badge_font)
    b_w = b_bbox[2] - b_bbox[0]
    b_h = b_bbox[3] - b_bbox[1]
    pill_pad_x, pill_pad_y = 16, 6
    pill_x0 = (w - b_w) // 2 - pill_pad_x
    pill_x1 = (w + b_w) // 2 + pill_pad_x
    pill_y1 = cursor_y + b_h + pill_pad_y * 2
    draw.rounded_rectangle([pill_x0, cursor_y, pill_x1, pill_y1], radius=14, fill="#E2E8F0")
    draw.text(((w - b_w) // 2, cursor_y + pill_pad_y), badge_text, fill=text_dark, font=badge_font)
    cursor_y = pill_y1 + int(h * 0.022)

    if title_text.strip():
        t_clean = title_text.strip()
        t_bbox = draw.textbbox((0, 0), t_clean, font=title_font)
        t_w = t_bbox[2] - t_bbox[0]
        t_h = t_bbox[3] - t_bbox[1]
        draw.text(((w - t_w) // 2, cursor_y), t_clean, fill=text_dark, font=title_font)
        cursor_y += t_h + int(h * 0.02)

    sub_h = 0
    if subtitle_text.strip():
        s_bbox = draw.textbbox((0, 0), subtitle_text.strip(), font=sub_font)
        sub_h = s_bbox[3] - s_bbox[1] + int(h * 0.025)

    bottom_limit = h - margin - bottom_offset - int(h * 0.03) - sub_h
    avail_h = max(120, bottom_limit - cursor_y)
    avail_w = w - 2 * margin - int(w * 0.14)
    qr_size = max(120, min(avail_w, avail_h))

    qr_img = build_qr_image(data, qr_size, qr_color, logo_img=logo_img)
    qr_x = (w - qr_size) // 2
    qr_y = cursor_y + max(0, (avail_h - qr_size) // 2)
    card.paste(qr_img, (qr_x, qr_y))

    if subtitle_text.strip():
        s_clean = subtitle_text.strip()
        s_bbox = draw.textbbox((0, 0), s_clean, font=sub_font)
        s_w = s_bbox[2] - s_bbox[0]
        sub_y = h - margin - bottom_offset - int(h * 0.03) - (s_bbox[3] - s_bbox[1])
        draw.text(((w - s_w) // 2, sub_y), s_clean, fill=text_muted, font=sub_font)

    return card


st.title("QR Code & Printable Card Generator")

left_col, right_col = st.columns([1.15, 1])

with left_col:
    st.subheader("1. Platform & Link")
    preset = st.selectbox("Preset", list(DEFAULT_PRESETS.keys()))
    st.caption(PRESET_HINTS.get(preset, "Enter the full link or text to encode"))

    if preset == "Contact (vCard)":
        c1, c2 = st.columns(2)
        first_name = c1.text_input("First Name", value="Jane")
        last_name = c2.text_input("Last Name", value="Doe")
        company = c1.text_input("Company", value="Studio Example")
        phone = c2.text_input("Phone (+code)", value="+15551234567")
        email = c1.text_input("Email", value="hello@example.com")
        website = c2.text_input("Website", value="https://example.com")

        full_name = f"{first_name.strip()} {last_name.strip()}".strip() or company.strip() or "Contact"
        vcard_lines = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"N:{last_name.strip()};{first_name.strip()};;;",
            f"FN:{full_name}",
        ]
        if company.strip():
            vcard_lines.append(f"ORG:{company.strip()}")
        if phone.strip():
            vcard_lines.append(f"TEL;TYPE=CELL:{phone.strip()}")
        if email.strip():
            vcard_lines.append(f"EMAIL:{email.strip()}")
        if website.strip():
            vcard_lines.append(f"URL:{website.strip()}")
        vcard_lines.append("END:VCARD")
        qr_data = "\r\n".join(vcard_lines)
    else:
        qr_data = st.text_input("Link / Text", value=DEFAULT_PRESETS[preset])

    st.subheader("2. Text, Format & Center Logo")
    f_col1, f_col2 = st.columns(2)
    title_text = f_col1.text_input("Title (leave empty to hide)", value=f"Our {preset}")
    format_name = f_col2.selectbox("Card Format", list(CARD_FORMATS.keys()))
    subtitle_text = st.text_input("Subtitle", value="Scan the QR Code with your phone")

    uploaded_logo = st.file_uploader("Center QR Logo (optional)", type=["png", "jpg", "jpeg", "webp"])
    logo_img = Image.open(uploaded_logo).convert("RGBA") if uploaded_logo else None

    st.subheader("3. Colors & Adjustable Band")
    col_a, col_b, col_c = st.columns(3)
    qr_color = col_a.color_picker("QR Code Color", "#111827")
    card_bg = col_b.color_picker("Card Background", "#FFFFFF")
    band_color = col_c.color_picker("Band Color", "#1D4ED8")

    b_col1, b_col2 = st.columns([2, 1])
    band_pct = b_col1.slider("Band Height (%)", min_value=0, max_value=22, value=10)
    band_pos = b_col2.selectbox("Band Position", ["Top", "Bottom"])

with right_col:
    st.subheader("4. Card Preview & Export")
    if qr_data.strip():
        card_img = render_card(
            preset_name=preset,
            data=qr_data.strip(),
            format_name=format_name,
            title_text=title_text,
            subtitle_text=subtitle_text,
            qr_color=qr_color,
            card_bg=card_bg,
            band_color=band_color,
            band_pct=band_pct,
            band_pos=band_pos,
            logo_img=logo_img,
        )
        st.image(card_img, use_container_width=True)

        slug = preset.lower().replace(" ", "_").replace("(", "").replace(")", "") + "_card"

        png_buf = io.BytesIO()
        card_img.save(png_buf, format="PNG", dpi=(300, 300))

        pdf_buf = io.BytesIO()
        card_img.save(pdf_buf, format="PDF", resolution=300.0)

        dl1, dl2 = st.columns(2)
        dl1.download_button(
            label="Download PNG (300 DPI)",
            data=png_buf.getvalue(),
            file_name=f"{slug}.png",
            mime="image/png",
            use_container_width=True,
        )
        dl2.download_button(
            label="Download Print-Ready PDF",
            data=pdf_buf.getvalue(),
            file_name=f"{slug}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    else:
        st.info("Enter a link or contact details on the left to preview your card.")

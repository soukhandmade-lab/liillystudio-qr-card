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
) -> Image.Image:
    card_w, card_h = CARD_FORMATS[card_format]
    card = Image.new("RGB", (card_w, card_h), card_bg)
    draw = ImageDraw.Draw(card)

    margin = 24 if card_w > card_h else 36
    if show_border:
        draw.rectangle(
            [margin, margin, card_w - margin, card_h - margin],
            outline=fg_color,
            width=4 if card_w > card_h else 5,
        )

    inner_top = margin + 22
    inner_bottom = card_h - margin - 22

    is_landscape = card_w > card_h
    title_clean = title_text.strip()
    sub_clean = subtitle_text.strip()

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

    return card

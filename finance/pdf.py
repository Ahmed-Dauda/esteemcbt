from io import BytesIO
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
)


BRAND = colors.HexColor('#4676EF')
LIGHT = colors.HexColor('#f0f0f0')
RED   = colors.HexColor('#c0392b')
GREEN = colors.HexColor('#27ae60')


def build_family_statement_pdf(
    *,
    school_name,
    family_name,
    session_name,
    term_name,
    students_data,   # list of dicts: {student_name, student_class, admission_no, records}
):
    """
    One PDF for a whole family:
      - Cover page: summary of every child + family total
      - One page per child: their weekly ledger
    """
    from reportlab.platypus import PageBreak
    from datetime import date as _date

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        topMargin=1.5 * cm,  bottomMargin=1.5 * cm,
        title=f"Family Statement - {family_name}",
    )

    styles = getSampleStyleSheet()
    h_title = ParagraphStyle('f_title', parent=styles['Title'],
                             textColor=BRAND, fontSize=18, spaceAfter=6)
    h_sub   = ParagraphStyle('f_sub',   parent=styles['Normal'],
                             fontSize=11, textColor=colors.HexColor('#555'))
    h_meta  = ParagraphStyle('f_meta',  parent=styles['Normal'],
                             fontSize=10, leading=14)
    h_head  = ParagraphStyle('f_head',  parent=styles['Heading2'],
                             textColor=BRAND, fontSize=13, spaceAfter=6)

    story = []

    # ============================================================
    # COVER PAGE
    # ============================================================
    story.append(Paragraph(school_name or "School", h_title))
    story.append(Paragraph("Family Account Statement", h_sub))
    story.append(Spacer(1, 14))

    meta = [
        [Paragraph("<b>Family:</b>",  h_meta), Paragraph(family_name or "—",  h_meta)],
        [Paragraph("<b>Session:</b>", h_meta), Paragraph(session_name or "—", h_meta)],
        [Paragraph("<b>Term:</b>",    h_meta), Paragraph(term_name or "—",    h_meta)],
    ]
    meta_tbl = Table(meta, colWidths=[3 * cm, 8 * cm])
    meta_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 20))

    story.append(Paragraph("Children Summary", h_head))

    sum_data = [["Student", "Class", "Adm. No",
                 "Opening", "Deposits", "Expenses", "Closing"]]
    grand_open = grand_dep = grand_exp = grand_close = 0.0

    for student_entry in students_data:
        recs = student_entry.get('records') or []
        if not recs:
            continue

        opening  = float(recs[0].balance_brought_forward or 0)
        closing  = float(recs[-1].current_balance or 0)
        deposits = sum(float(x.initial_total_deposit or 0) for x in recs)
        expenses = sum(float(x.total_expense or 0) for x in recs)

        grand_open  += opening
        grand_dep   += deposits
        grand_exp   += expenses
        grand_close += closing

        sum_data.append([
            student_entry.get('student_name', '—'),
            student_entry.get('student_class', '—'),
            student_entry.get('admission_no', '—'),
            f"{opening:,.1f}",
            f"{deposits:,.1f}",
            f"{expenses:,.1f}",
            f"{closing:,.1f}",
        ])

    sum_data.append([
        "FAMILY TOTAL", "", "",
        f"{grand_open:,.1f}",
        f"{grand_dep:,.1f}",
        f"{grand_exp:,.1f}",
        f"{grand_close:,.1f}",
    ])

    sum_tbl = Table(
        sum_data,
        colWidths=[4.5 * cm, 3 * cm, 2 * cm, 2.3 * cm, 2.3 * cm, 2.3 * cm, 2.3 * cm],
    )
    sum_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), BRAND),
        ('TEXTCOLOR',  (0, 0), (-1, 0), colors.white),
        ('FONTNAME',   (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE',   (0, 0), (-1, 0), 9),
        ('FONTSIZE',   (0, 1), (-1, -1), 9),
        ('GRID',       (0, 0), (-1, -1), 0.4, colors.grey),
        ('ALIGN',      (3, 1), (-1, -1), 'RIGHT'),
        ('VALIGN',     (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#dfe6f5')),
        ('FONTNAME',   (0, -1), (-1, -1), 'Helvetica-Bold'),
    ]))
    story.append(sum_tbl)
    story.append(Spacer(1, 15))
    story.append(Paragraph(
        f"Generated on {_date.today().strftime('%d %b %Y')}",
        h_sub,
    ))

    # ============================================================
    # ONE PAGE PER CHILD
    # ============================================================
    total_children = len(students_data)

    for idx, student_entry in enumerate(students_data, start=1):
        story.append(PageBreak())

        student_name = student_entry.get('student_name', '—')
        student_class = student_entry.get('student_class', '—')
        admission_no  = student_entry.get('admission_no', '—')
        recs          = student_entry.get('records') or []

        story.append(Paragraph(school_name or "School", h_title))
        story.append(Paragraph(
            f"Student Statement — {student_name} "
            f"<font color='#888' size='10'>({idx} of {total_children})</font>",
            h_sub,
        ))
        story.append(Spacer(1, 10))

        # ---- Student meta ----
        meta = [
            [Paragraph("<b>Student:</b>", h_meta),  Paragraph(student_name, h_meta),
             Paragraph("<b>Class:</b>",   h_meta),  Paragraph(student_class, h_meta)],
            [Paragraph("<b>Adm. No:</b>", h_meta),  Paragraph(admission_no, h_meta),
             Paragraph("<b>Session:</b>", h_meta),  Paragraph(session_name or '—', h_meta)],
            [Paragraph("<b>Term:</b>",    h_meta),  Paragraph(term_name or '—', h_meta),
             Paragraph("", h_meta),                 Paragraph("", h_meta)],
        ]
        meta_tbl = Table(meta, colWidths=[2.5 * cm, 6 * cm, 2.5 * cm, 6 * cm])
        meta_tbl.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(meta_tbl)
        story.append(Spacer(1, 12))

        # ---- Ledger table ----
        header = ["Week", "BBF", "Deposit", "Available",
                  "Shop", "Caps", "Haircut", "Others",
                  "Total Exp", "Balance", "Status"]
        data = [header]

        total_dep = total_exp = 0.0
        for rec in recs:
            total_dep += float(rec.initial_total_deposit or 0)
            total_exp += float(rec.total_expense or 0)
            week = rec.week_start.strftime("%d %b %y") if rec.week_start else "—"
            data.append([
                week,
                f"{float(rec.balance_brought_forward or 0):,.1f}",
                f"{float(rec.initial_total_deposit or 0):,.1f}",
                f"{float(rec.total_deposit or 0):,.1f}",
                f"{float(rec.school_shop or 0):,.1f}",
                f"{float(rec.caps or 0):,.1f}",
                f"{float(rec.haircut or 0):,.1f}",
                f"{float(rec.others or 0):,.1f}",
                f"{float(rec.total_expense or 0):,.1f}",
                f"{float(rec.current_balance or 0):,.1f}",
                "Exhausted" if rec.status == 'exhausted' else "Available",
            ])

        if recs:
            closing = float(recs[-1].current_balance or 0)
        else:
            closing = 0.0

        data.append(["TOTAL", "", f"{total_dep:,.1f}", "", "", "", "", "",
                     f"{total_exp:,.1f}", f"{closing:,.1f}", ""])

        col_widths = [1.7 * cm, 1.5 * cm, 1.6 * cm, 1.7 * cm,
                      1.4 * cm, 1.3 * cm, 1.5 * cm, 1.4 * cm,
                      1.6 * cm, 1.7 * cm, 2.1 * cm]
        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), BRAND),
            ('TEXTCOLOR',  (0, 0), (-1, 0), colors.white),
            ('FONTNAME',   (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0, 0), (-1, 0), 8),
            ('FONTSIZE',   (0, 1), (-1, -1), 8),
            ('GRID',       (0, 0), (-1, -1), 0.35, colors.grey),
            ('ALIGN',      (1, 1), (-2, -1), 'RIGHT'),
            ('VALIGN',     (0, 0), (-1, -1), 'MIDDLE'),
            *[('BACKGROUND', (0, i), (-1, i), LIGHT)
              for i in range(2, len(data), 2)],
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#dfe6f5')),
            ('FONTNAME',   (0, -1), (-1, -1), 'Helvetica-Bold'),
        ]))
        story.append(tbl)

    doc.build(story)
    buf.seek(0)
    return buf


def build_student_statement_pdf(
    *,
    school_name,
    student_name,
    student_class,
    admission_no,
    session_name,
    term_name,
    records,
):
    """
    records: list of FinanceRecord objects, already ordered by week.
    Returns a BytesIO positioned at 0.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"Statement - {student_name}",
    )

    styles = getSampleStyleSheet()
    h_title  = ParagraphStyle('title',  parent=styles['Title'],
                              textColor=BRAND, fontSize=16, spaceAfter=4)
    h_sub    = ParagraphStyle('sub',    parent=styles['Normal'],
                              fontSize=10, textColor=colors.HexColor('#555'))
    h_meta   = ParagraphStyle('meta',   parent=styles['Normal'],
                              fontSize=10, leading=14)
    cell_par = ParagraphStyle('cell',   parent=styles['Normal'],
                              fontSize=8, leading=10)

    story = []

    # ---------- Header ----------
    story.append(Paragraph(school_name or "School", h_title))
    story.append(Paragraph("Student Account Statement", h_sub))
    story.append(Spacer(1, 10))

    # ---------- Student meta ----------
    meta_data = [
        [Paragraph("<b>Student:</b>", h_meta), Paragraph(student_name or "—", h_meta),
         Paragraph("<b>Class:</b>", h_meta),   Paragraph(student_class or "—", h_meta)],
        [Paragraph("<b>Admission No:</b>", h_meta), Paragraph(admission_no or "—", h_meta),
         Paragraph("<b>Session:</b>", h_meta), Paragraph(session_name or "—", h_meta)],
        [Paragraph("<b>Term:</b>", h_meta), Paragraph(term_name or "—", h_meta),
         Paragraph("", h_meta), Paragraph("", h_meta)],
    ]
    meta_tbl = Table(meta_data, colWidths=[3.2*cm, 5.5*cm, 3.2*cm, 5.5*cm])
    meta_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING',    (0, 0), (-1, -1), 2),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 12))

    # ---------- Ledger table ----------
    header = [
        "Week", "BBF", "Deposit", "Available",
        "Shop", "Caps", "Haircut", "Others",
        "Total Exp", "Balance", "Status",
    ]
    data = [header]

    total_dep = 0.0
    total_exp = 0.0
    for r in records:
        total_dep += float(r.initial_total_deposit or 0)
        total_exp += float(r.total_expense or 0)
        week = r.week_start.strftime("%d %b %y") if r.week_start else "—"
        data.append([
            week,
            f"{float(r.balance_brought_forward or 0):,.1f}",
            f"{float(r.initial_total_deposit or 0):,.1f}",
            f"{float(r.total_deposit or 0):,.1f}",
            f"{float(r.school_shop or 0):,.1f}",
            f"{float(r.caps or 0):,.1f}",
            f"{float(r.haircut or 0):,.1f}",
            f"{float(r.others or 0):,.1f}",
            f"{float(r.total_expense or 0):,.1f}",
            f"{float(r.current_balance or 0):,.1f}",
            "Exhausted" if r.status == 'exhausted' else "Available",
        ])

    opening = float(records[0].balance_brought_forward or 0) if records else 0.0
    closing = float(records[-1].current_balance or 0)        if records else 0.0

    # Footer totals
    footer = [
        "TOTAL", "", f"{total_dep:,.1f}", "", "", "", "", "",
        f"{total_exp:,.1f}", f"{closing:,.1f}", "",
    ]
    data.append(footer)

    col_widths = [1.7*cm, 1.5*cm, 1.6*cm, 1.7*cm,
                  1.4*cm, 1.3*cm, 1.5*cm, 1.4*cm,
                  1.6*cm, 1.7*cm, 2.1*cm]

    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        # header
        ('BACKGROUND', (0, 0), (-1, 0), BRAND),
        ('TEXTCOLOR',  (0, 0), (-1, 0), colors.white),
        ('FONTNAME',   (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE',   (0, 0), (-1, 0), 8),
        ('ALIGN',      (1, 0), (-1, 0), 'CENTER'),
        # body
        ('FONTSIZE',   (0, 1), (-1, -1), 8),
        ('GRID',       (0, 0), (-1, -1), 0.35, colors.grey),
        ('ALIGN',      (1, 1), (-2, -1), 'RIGHT'),
        ('VALIGN',     (0, 0), (-1, -1), 'MIDDLE'),
        # zebra
        *[('BACKGROUND', (0, i), (-1, i), LIGHT)
          for i in range(2, len(data), 2)],
        # footer
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#dfe6f5')),
        ('FONTNAME',   (0, -1), (-1, -1), 'Helvetica-Bold'),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 15))

    # ---------- Summary box ----------
    summary = [
        [Paragraph("<b>Opening Balance</b>", h_meta), Paragraph(f"{opening:,.1f}", h_meta)],
        [Paragraph("<b>Total Deposits</b>", h_meta),  Paragraph(f"{total_dep:,.1f}", h_meta)],
        [Paragraph("<b>Total Expenses</b>", h_meta),  Paragraph(f"{total_exp:,.1f}", h_meta)],
        [Paragraph("<b>Closing Balance</b>", h_meta), Paragraph(f"{closing:,.1f}", h_meta)],
    ]
    sum_tbl = Table(summary, colWidths=[4*cm, 4*cm], hAlign='RIGHT')
    sum_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 3), colors.HexColor('#f8f9fa')),
        ('BOX',        (0, 0), (-1, -1), 0.4, colors.grey),
        ('INNERGRID',  (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ('ALIGN',      (1, 0), (1, -1), 'RIGHT'),
        ('LEFTPADDING',  (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING',   (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING',(0, 0), (-1, -1), 5),
    ]))
    story.append(sum_tbl)

    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"Generated on {__import__('datetime').date.today().strftime('%d %b %Y')}",
        h_sub,
    ))

    doc.build(story)
    buf.seek(0)
    return buf


def build_deposit_receipt_pdf(
    *,
    school_name,
    student_name,
    student_class,
    admission_no,
    amount,
    balance_before,
    balance_after,
    received_by,
    record_sn,
    week_start=None,
    is_reprint=False,
):
    """
    Small thermal/A5-friendly deposit receipt.
    Page size: 80mm wide (standard thermal roll), auto height.
    """
    from reportlab.lib.units import mm

    # 80mm width, ~150mm tall — fits most thermal printers
    page_width  = 80 * mm
    page_height = 150 * mm

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=(page_width, page_height),
        leftMargin=5 * mm,
        rightMargin=5 * mm,
        topMargin=5 * mm,
        bottomMargin=5 * mm,
        title=f"Receipt #{record_sn}",
    )

    styles = getSampleStyleSheet()
    h_school = ParagraphStyle(
        'r_school', parent=styles['Title'],
        textColor=BRAND, fontSize=13, alignment=1, spaceAfter=2,
    )
    h_sub = ParagraphStyle(
        'r_sub', parent=styles['Normal'],
        fontSize=9, alignment=1, textColor=colors.HexColor('#555'),
    )
    h_label = ParagraphStyle(
        'r_label', parent=styles['Normal'],
        fontSize=8, textColor=colors.HexColor('#888'),
    )
    h_value = ParagraphStyle(
        'r_value', parent=styles['Normal'],
        fontSize=10, textColor=colors.black,
    )
    h_big = ParagraphStyle(
        'r_big', parent=styles['Normal'],
        fontSize=14, textColor=BRAND, alignment=1,
    )

    story = []

    # ---------- Header ----------
    story.append(Paragraph(school_name or "School", h_school))
    story.append(Paragraph("DEPOSIT RECEIPT", h_sub))
    story.append(Spacer(1, 6))

    if is_reprint:
        story.append(Paragraph(
            "<font color='#c0392b'><b>** REPRINT **</b></font>",
            h_sub,
        ))
        story.append(Spacer(1, 4))

    # ---------- Info rows ----------
    def row(label, value):
        return [
            Paragraph(label, h_label),
            Paragraph(str(value), h_value),
        ]

    info_data = [
        row("Receipt #",    record_sn),
        row("Date",         (week_start.strftime('%d %b %Y') if week_start else '—')),
        row("Student",      student_name),
        row("Class",        student_class),
    ]
    if admission_no and admission_no != '—':
        info_data.append(row("Adm. No", admission_no))

    info_tbl = Table(info_data, colWidths=[20 * mm, 50 * mm])
    info_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('TOPPADDING',    (0, 0), (-1, -1), 1),
    ]))
    story.append(info_tbl)
    story.append(Spacer(1, 8))

    # ---------- Amount box ----------
    amount_tbl = Table(
        [[Paragraph(f"<b>₦{float(amount or 0):,.1f}</b>", h_big)]],
        colWidths=[70 * mm],
    )
    amount_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0f6ff')),
        ('BOX',        (0, 0), (-1, -1), 0.6, BRAND),
        ('TOPPADDING',    (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
    ]))
    story.append(amount_tbl)
    story.append(Spacer(1, 8))

    # ---------- Balance breakdown ----------
    balance_data = [
        [Paragraph("Balance Before", h_label),
         Paragraph(f"₦{float(balance_before or 0):,.1f}", h_value)],
        [Paragraph("This Deposit",  h_label),
         Paragraph(f"₦{float(amount or 0):,.1f}", h_value)],
        [Paragraph("<b>New Balance</b>", h_label),
         Paragraph(f"<b>₦{float(balance_after or 0):,.1f}</b>", h_value)],
    ]
    bal_tbl = Table(balance_data, colWidths=[35 * mm, 35 * mm])
    bal_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING',    (0, 0), (-1, -1), 3),
        ('LINEABOVE', (0, -1), (-1, -1), 0.5, colors.grey),
        ('ALIGN',     (1, 0), (1, -1), 'RIGHT'),
    ]))
    story.append(bal_tbl)
    story.append(Spacer(1, 10))

    # ---------- Footer ----------
    story.append(Paragraph("Received by:", h_label))
    story.append(Spacer(1, 2))
    story.append(Paragraph(received_by or "—", h_value))
    story.append(Spacer(1, 12))

    story.append(Paragraph("_ _ _ _ _ _ _ _ _ _ _ _ _", h_sub))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Signature", h_sub))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Thank you!", h_sub))

    doc.build(story)
    buf.seek(0)
    return buf


def build_class_statements_pdf(
    *,
    school_name,
    class_name,
    session_name,
    term_name,
    students_data,   # list of dicts: {student_name, student_class, admission_no, records}
):
    """
    One landscape A4 PDF for a whole class, designed to print cleanly
    (including on black-and-white printers):
      - Cover page: class summary (one row per student + class total)
      - One page per student: summary strip, then the weekly ledger

    Design: white background, thin rules, light-grey table headers and one
    accent colour (BRAND) used only for rules and headings. Uses very little ink.

    Relies on BRAND (a reportlab colour) already defined in your module.
    """
    from datetime import date as _date
    from io import BytesIO
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        BaseDocTemplate, Frame, KeepInFrame, PageBreak, PageTemplate,
        Paragraph, Spacer, Table, TableStyle,
    )

    # ------------------------------------------------------------
    # Page geometry & palette
    # ------------------------------------------------------------
    PAGE_W_FULL, _ = landscape(A4)
    MARGIN = 1.5 * cm
    W = PAGE_W_FULL - 2 * MARGIN            # usable width (26.7 cm)

    INK     = colors.HexColor('#111827')
    MUTED   = colors.HexColor('#6b7280')
    RULE    = colors.HexColor('#d1d5db')
    HEAD_BG = colors.HexColor('#eef1f6')    # light grey-blue for table headers
    TINT    = colors.HexColor('#f6f7fa')    # very light fill for key figures
    GOOD    = colors.HexColor('#166534')
    BAD     = colors.HexColor('#b91c1c')

    def money(v):
        return f"{float(v or 0):,.2f}"

    def esc(v, default="—"):
        s = str(v).strip() if v not in (None, "") else ""
        return escape(s or default)

    # ------------------------------------------------------------
    # Styles
    # ------------------------------------------------------------
    base = getSampleStyleSheet()['Normal']

    def P(name, **kw):
        kw.setdefault('fontName', 'Helvetica')
        return ParagraphStyle(name, parent=base, **kw)

    s_school   = P('school', fontName='Helvetica-Bold', fontSize=17, leading=21,
                   textColor=INK)
    s_doctitle = P('doctitle', fontName='Helvetica-Bold', fontSize=11, leading=14,
                   textColor=BRAND, alignment=TA_RIGHT)
    s_label    = P('lbl', fontName='Helvetica-Bold', fontSize=7, leading=9,
                   textColor=MUTED)
    s_value    = P('val', fontName='Helvetica-Bold', fontSize=10.5, leading=13,
                   textColor=INK)
    s_head     = P('hd', fontName='Helvetica-Bold', fontSize=11.5, leading=15,
                   textColor=BRAND)
    s_cell     = P('cell', fontSize=9.5, leading=12, textColor=INK,
                   alignment=TA_LEFT)
    s_card_l   = P('c_l', fontName='Helvetica-Bold', fontSize=7.5, leading=10,
                   textColor=MUTED)
    s_card_v   = P('c_v', fontName='Helvetica-Bold', fontSize=13, leading=17,
                   textColor=INK)
    s_note     = P('note', fontSize=10.5, leading=15, textColor=MUTED,
                   alignment=TA_CENTER)

    # ------------------------------------------------------------
    # Reusable blocks
    # ------------------------------------------------------------
    def header(title):
        """School name on the left, document title on the right, accent rule below."""
        t = Table(
            [[Paragraph(esc(school_name, "School"), s_school),
              Paragraph(esc(title).upper(), s_doctitle)]],
            colWidths=[W * 0.65, W * 0.35],
        )
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
            ('LEFTPADDING',  (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING',    (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
            ('LINEBELOW', (0, 0), (-1, -1), 1.6, BRAND),
        ]))
        return t

    def info_strip(pairs, widths):
        """pairs: [(label, value), ...] shown as small label over bold value."""
        t = Table(
            [[Paragraph(l.upper(), s_label) for l, _ in pairs],
             [Paragraph(esc(v), s_value) for _, v in pairs]],
            colWidths=widths,
        )
        t.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING',  (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING',    (0, 0), (-1, 0), 0),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 2),
            ('TOPPADDING',    (0, 1), (-1, 1), 0),
            ('BOTTOMPADDING', (0, 1), (-1, 1), 8),
            ('LINEBELOW', (0, 1), (-1, 1), 0.5, RULE),
        ]))
        return t

    def summary_cards(opening, deposits, expenses, closing):
        def card(label, value):
            return [Paragraph(label.upper(), s_card_l),
                    Paragraph(f"NGN {money(value)}", s_card_v)]
        t = Table(
            [[card("Opening balance", opening),
              card("Total deposits", deposits),
              card("Total expenses", expenses),
              card("Closing balance", closing)]],
            colWidths=[W / 4.0] * 4,
        )
        t.setStyle(TableStyle([
            ('BOX',       (0, 0), (-1, -1), 0.6, RULE),
            ('LINEAFTER', (0, 0), (2, 0), 0.6, RULE),
            ('BACKGROUND', (3, 0), (3, 0), TINT),          # highlight closing balance
            ('LINEABOVE', (3, 0), (3, 0), 1.6, BRAND),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING',  (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING',    (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        return t

    def base_table_style(n_cols):
        """Shared look for the summary and ledger tables."""
        return [
            # header: light fill, dark bold text, accent line underneath
            ('BACKGROUND', (0, 0), (-1, 0), HEAD_BG),
            ('TEXTCOLOR',  (0, 0), (-1, 0), INK),
            ('FONTNAME',   (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0, 0), (-1, 0), 8.5),
            ('LINEBELOW',  (0, 0), (-1, 0), 1.0, BRAND),
            # body
            ('FONTNAME',   (0, 1), (-1, -2), 'Helvetica'),
            ('FONTSIZE',   (0, 1), (-1, -1), 9.5),
            ('TEXTCOLOR',  (0, 1), (-1, -1), INK),
            ('LINEBELOW',  (0, 1), (-1, -2), 0.4, RULE),
            ('VALIGN',     (0, 0), (-1, -1), 'MIDDLE'),
            # total row
            ('FONTNAME',   (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('LINEABOVE',  (0, -1), (-1, -1), 1.0, INK),
            ('LINEBELOW',  (0, -1), (-1, -1), 1.0, INK),
            ('BACKGROUND', (0, -1), (-1, -1), TINT),
        ]

    def draw_page(canvas, doc):
        canvas.saveState()
        pw, _ph = landscape(A4)
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 1.25 * cm, pw - MARGIN, 1.25 * cm)
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            MARGIN, 0.75 * cm,
            f"{school_name or 'School'}  |  {class_name}  |  "
            f"{session_name}  |  {term_name}",
        )
        canvas.drawRightString(
            pw - MARGIN, 0.75 * cm,
            f"Printed {_date.today().strftime('%d %b %Y')}  |  Page {doc.page}",
        )
        canvas.restoreState()

    # ------------------------------------------------------------
    # Document
    # ------------------------------------------------------------
    PAGE_W, PAGE_H = landscape(A4)
    TOP_M, BOTTOM_M = 1.2 * cm, 1.8 * cm
    FRAME_H = PAGE_H - TOP_M - BOTTOM_M

    buf = BytesIO()
    doc = BaseDocTemplate(
        buf, pagesize=landscape(A4),
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=TOP_M, bottomMargin=BOTTOM_M,
        title=f"Class Statement - {class_name}",
        author=school_name or "School",
    )
    # zero-padding frame so every table/heading lines up exactly with the margins
    frame = Frame(MARGIN, BOTTOM_M, W, FRAME_H, id='main',
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id='all', frames=[frame], onPage=draw_page)])
    story = []

    # ============================================================
    # COVER PAGE — class summary
    # ============================================================
    story.append(header("Class Account Statements"))
    story.append(Spacer(1, 12))
    story.append(info_strip(
        [("Class", class_name), ("Session", session_name),
         ("Term", term_name), ("Students", len(students_data))],
        [W * 0.25] * 4,
    ))
    story.append(Spacer(1, 14))
    story.append(Paragraph("Class Summary", s_head))
    story.append(Spacer(1, 6))

    sum_data = [["S/N", "Student", "Class", "Adm. No",
                 "Opening", "Deposits", "Expenses", "Closing"]]
    g_open = g_dep = g_exp = g_close = 0.0

    for n, entry in enumerate(students_data, start=1):
        recs = entry.get('records') or []
        if recs:
            opening  = float(recs[0].balance_brought_forward or 0)
            closing  = float(recs[-1].current_balance or 0)
            deposits = sum(float(x.initial_total_deposit or 0) for x in recs)
            expenses = sum(float(x.total_expense or 0) for x in recs)
        else:
            opening = closing = deposits = expenses = 0.0

        g_open += opening; g_dep += deposits
        g_exp += expenses; g_close += closing

        sum_data.append([
            str(n),
            Paragraph(esc(entry.get('student_name')), s_cell),
            Paragraph(esc(entry.get('student_class')), s_cell),
            Paragraph(esc(entry.get('admission_no')), s_cell),
            money(opening), money(deposits), money(expenses), money(closing),
        ])

    sum_data.append(["CLASS TOTAL", "", "", "",
                     money(g_open), money(g_dep), money(g_exp), money(g_close)])

    sum_tbl = Table(
        sum_data, repeatRows=1,
        colWidths=[1.4*cm, 8.0*cm, 3.0*cm, 3.3*cm,
                   2.75*cm, 2.75*cm, 2.75*cm, 2.75*cm],
    )
    sum_tbl.setStyle(TableStyle([
        *base_table_style(8),
        # alignment: S/N centre, text left, money right
        ('ALIGN',  (0, 0), (0, -1), 'CENTER'),
        ('ALIGN',  (1, 0), (3, -1), 'LEFT'),
        ('ALIGN',  (4, 0), (-1, -1), 'RIGHT'),
        # padding
        ('LEFTPADDING',  (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING',    (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        # total row label spans the first four columns
        ('SPAN',  (0, -1), (3, -1)),
        ('ALIGN', (0, -1), (3, -1), 'LEFT'),
        # emphasise closing balance
        ('FONTNAME', (7, 1), (7, -2), 'Helvetica-Bold'),
    ]))
    story.append(sum_tbl)

    # ============================================================
    # ONE PAGE PER STUDENT
    # ============================================================
    LEDGER_HEAD = ["Week", "BBF", "Deposit", "Available", "Shop", "Caps",
                   "Haircut", "Others", "Total Exp", "Balance", "Status"]
    LEDGER_W = [2.7*cm, 2.4*cm, 2.4*cm, 2.6*cm, 2.2*cm, 2.0*cm,
                2.2*cm, 2.2*cm, 2.6*cm, 2.6*cm, 2.8*cm]

    # Per-student page: the ledger gets whatever height the fixed blocks leave over
    def fit_row_style(n_rows, table_h):
        """Pick font size / padding so n_rows (incl. header + total) fit one page."""
        row_h = table_h / max(n_rows, 1)
        for fs in (9.5, 9.0, 8.5, 8.0, 7.5):
            pad = (row_h - fs * 1.2) / 2.0
            if pad >= 3.0 or fs == 7.5:
                return fs, max(min(pad, 4.5), 1.2)
        return 7.5, 1.2

    for entry in students_data:
        story.append(PageBreak())

        recs = entry.get('records') or []

        total_dep = sum(float(r.initial_total_deposit or 0) for r in recs)
        total_exp = sum(float(r.total_expense or 0) for r in recs)
        opening_val = float(recs[0].balance_brought_forward or 0) if recs else 0.0
        closing_val = float(recs[-1].current_balance or 0) if recs else 0.0

        block = []                           # everything for this student's page
        block.append(header("Student Account Statement"))
        block.append(Spacer(1, 12))
        block.append(info_strip(
            [("Student", entry.get('student_name')),
             ("Class", entry.get('student_class')),
             ("Adm. No", entry.get('admission_no')),
             ("Session", session_name),
             ("Term", term_name)],
            [W * 0.34, W * 0.14, W * 0.16, W * 0.18, W * 0.18],
        ))
        block.append(Spacer(1, 10))
        block.append(summary_cards(opening_val, total_dep, total_exp, closing_val))
        block.append(Spacer(1, 14))
        block.append(Paragraph("Weekly Ledger", s_head))
        block.append(Spacer(1, 6))

        if recs:
            data = [LEDGER_HEAD]
            status_rows = []                       # (row_index, exhausted?)
            for i, rec in enumerate(recs, start=1):
                week = rec.week_start.strftime("%d %b %Y") if rec.week_start else "—"
                exhausted = (rec.status == 'exhausted')
                status_rows.append((i, exhausted))
                data.append([
                    week,
                    money(rec.balance_brought_forward),
                    money(rec.initial_total_deposit),
                    money(rec.total_deposit),
                    money(rec.school_shop),
                    money(rec.caps),
                    money(rec.haircut),
                    money(rec.others),
                    money(rec.total_expense),
                    money(rec.current_balance),
                    "Exhausted" if exhausted else "Available",
                ])

            data.append(["TOTAL", "", money(total_dep), "", "", "", "", "",
                         money(total_exp), money(closing_val), ""])

            top_h = sum(el.wrap(W, FRAME_H)[1] for el in block)    # measured, not guessed
            fs, pad = fit_row_style(len(data), FRAME_H - top_h - 6)

            tbl = Table(data, colWidths=LEDGER_W, repeatRows=1)
            tbl.setStyle(TableStyle([
                *base_table_style(11),
                # alignment: week left, money right, status centre
                ('ALIGN',  (0, 0), (0, -1), 'LEFT'),
                ('ALIGN',  (1, 0), (-2, -1), 'RIGHT'),
                ('ALIGN',  (-1, 0), (-1, -1), 'CENTER'),
                # size to fit one page (font + padding scale with number of weeks)
                ('FONTSIZE', (0, 1), (-1, -1), fs),
                ('FONTSIZE', (0, 0), (-1, 0), min(fs, 8.5)),
                ('LEADING',  (0, 0), (-1, -1), fs * 1.2),
                ('LEFTPADDING',  (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING',    (0, 0), (-1, -1), pad),
                ('BOTTOMPADDING', (0, 0), (-1, -1), pad),
                # emphasise Total Exp & Balance columns
                ('FONTNAME', (8, 1), (9, -2), 'Helvetica-Bold'),
                # status colours (text is explicit, so it also reads in B/W)
                *[('TEXTCOLOR', (-1, i), (-1, i), BAD if ex else GOOD)
                  for i, ex in status_rows],
                *[('FONTNAME', (-1, i), (-1, i), 'Helvetica-Bold')
                  for i, _ in status_rows],
            ]))
            block.append(tbl)
        else:
            note = Table(
                [[Paragraph("No transactions were recorded for this student "
                            "during this session and term.", s_note)]],
                colWidths=[W],
            )
            note.setStyle(TableStyle([
                ('BOX', (0, 0), (-1, -1), 0.5, RULE),
                ('TOPPADDING',    (0, 0), (-1, -1), 28),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 28),
            ]))
            block.append(note)

        # Safety net: if a student still has too many rows, shrink the whole page
        # to fit rather than spilling onto a second page.
        story.append(KeepInFrame(W, FRAME_H, block, mode='shrink'))

    doc.build(story)
    buf.seek(0)
    return buf
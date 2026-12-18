"""Evidence-backed project assurance report (FR-10). Every finding lists the record IDs it rests on."""
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK = colors.HexColor("#0f1a24")
MUTED = colors.HexColor("#5b6773")
ACCENT = colors.HexColor("#c2620a")
LINE = colors.HexColor("#d7dde3")
SEV = {"critical": "#8f1d1d", "high": "#c2410c", "medium": "#a16207", "low": "#4d6b7a"}

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=18, textColor=INK, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, textColor=INK, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=8.8, leading=12, textColor=INK, alignment=TA_LEFT)
SMALL = ParagraphStyle("s", parent=BODY, fontSize=7.6, leading=10, textColor=MUTED)
CELL = ParagraphStyle("c", parent=BODY, fontSize=7.8, leading=10)
CELLB = ParagraphStyle("cb", parent=CELL, fontName="Helvetica-Bold")


def _e(s) -> str:
    return (str(s) if s is not None else "—").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _money(cur, v) -> str:
    return f"{cur} {v:,.0f}" if v is not None else "—"


def _pct(v) -> str:
    return f"{v:.0f}%" if v is not None else "—"


def _table(rows, widths, header=True):
    data = [[Paragraph(_e(c) if not isinstance(c, Paragraph) else "", CELLB if (header and i == 0) else CELL)
             if not isinstance(c, Paragraph) else c for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef1f4")))
    t.setStyle(TableStyle(style))
    return t


def _kv(rows):
    return _table([[Paragraph(f"<b>{_e(k)}</b>", CELL), Paragraph(_e(v), CELL)] for k, v in rows], [48 * mm, 124 * mm], header=False)


def build_pdf(rec: dict) -> bytes:
    p, st = rec["project"], rec["state"]
    cur = p["currency"]
    buf = io.BytesIO()
    gen = datetime.now().strftime("%Y-%m-%d %H:%M")

    def page(c, d):
        c.saveState()
        c.setFont("Helvetica", 7)
        c.setFillColor(MUTED)
        c.drawString(18 * mm, 10 * mm, f"FieldProof assurance report · {p['ref']} · generated {gen}")
        c.drawRightString(192 * mm, 10 * mm, f"Page {d.page}")
        if p["is_simulated"]:
            c.setFillColor(ACCENT)
            c.setFont("Helvetica-Bold", 7.5)
            c.drawString(18 * mm, 287 * mm, "SIMULATED DATA - fictional demonstration project")
        c.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"{p['ref']} Assurance Report", author="FieldProof")
    s = []
    W = 174 * mm

    s.append(Paragraph("PROJECT ASSURANCE REPORT", ParagraphStyle("k", parent=SMALL, textColor=ACCENT, fontName="Helvetica-Bold")))
    s.append(Paragraph(_e(p["name"]), H1))
    s.append(Paragraph(f"{_e(p['ref'])} · {_e(p['id'])} · {_e(p['location_name'])}", SMALL))
    s.append(Spacer(1, 6))
    pr = st["progress"]
    fn = st["finance"]
    me = st["measures"]
    head = [["Reported progress", "Independently observed", "Human-verified", "Disbursed (of contract)"],
            [_pct(pr["reported_pct"]), _pct(pr["observed_pct"]), _pct(pr["verified_pct"]),
             f"{_money(cur, fn['disbursed'])} ({_pct(fn['disbursed_pct_of_contract'])})"]]
    t = Table(head, colWidths=[W / 4] * 4)
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica", 7.5), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
                           ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 13), ("TEXTCOLOR", (0, 1), (-1, 1), INK),
                           ("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LINEBEFORE", (1, 0), (-1, -1), 0.4, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    s.append(t)
    s.append(Spacer(1, 4))
    open_d = [d for d in rec["discrepancies"] if d["status"] not in ("resolved", "dismissed")]
    s.append(Paragraph(
        f"<b>Assurance position.</b> Of the {pr['reported_pct']:.0f}% completion reported, {pr['observed_pct']:.0f}% is supported by "
        f"independent field inspection and {pr['verified_pct']:.0f}% by human verification decisions. "
        f"{len(open_d)} discrepancies remain open. Evidence completeness: "
        f"{me['evidence_completeness']['satisfied']}/{me['evidence_completeness']['required']} required items. "
        "This report records inconsistencies for investigation; it makes no finding of fraud or misconduct.", BODY))

    v = rec.get("verification")
    if v:
        from reportlab.graphics.barcode.qr import QrCodeWidget
        from reportlab.graphics.shapes import Drawing
        q = QrCodeWidget(v["url"])
        b = q.getBounds()
        size = 24 * mm
        dr = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
        dr.add(q)
        txt = Paragraph(
            f"<b>Check this report is genuine.</b> Scan the code or open <font color='#2c5d84'>{_e(v['url'])}</font> and drop this PDF "
            f"on the page. Its SHA-256 fingerprint was registered when it was issued; any change to the file breaks the match.<br/>"
            f"Report ID <b>{_e(v['id'])}</b> · audit chain head at issue <font face='Courier'>{_e(v['audit_head'][:24])}…</font>", SMALL)
        box = Table([[dr, txt]], colWidths=[28 * mm, W - 28 * mm])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        s.append(Spacer(1, 6))
        s.append(box)

    s.append(Paragraph("1. Project overview", H2))
    s.append(_kv([("Project ID / reference", f"{p['id']} / {p['ref']}"), ("Category", p["category"]),
                  ("Funding reference", p["funding_ref"]), ("Funder", p["funder"]), ("Implementing organisation", p["implementer"]),
                  ("Contractor", p["contractor"]), ("Independent monitor", p["monitor"]), ("Assurance organisation", p.get("assurance")),
                  ("Location", f"{p['location_name']} ({p['lat']}, {p['lng']})"),
                  ("Planned start / completion", f"{p['planned_start']} / {p['expected_completion']}"),
                  ("Lifecycle stage", p["lifecycle_stage"].replace("_", " ")), ("Objectives", p["objectives"]),
                  ("Expected beneficiaries", p["expected_beneficiaries"])]))

    s.append(Paragraph("2. Approved scope and budget", H2))
    s.append(Paragraph(_e(p["approved_scope"]), BODY))
    s.append(Spacer(1, 3))
    s.append(_kv([("Approved budget", _money(cur, p["approved_budget"])), ("Budget minus contract value", _money(cur, fn["budget_minus_contract"]))]))

    s.append(Paragraph("3. Contract information", H2))
    contract_docs = [d for d in rec["documents"] if d["kind"] == "contract"]
    s.append(_kv([("Contract reference", p["contract_ref"]), ("Contract value", _money(cur, p["contract_value"])),
                  ("Approved variations", _money(cur, fn["approved_variations"])), ("Adjusted contract value", _money(cur, fn["adjusted_contract_value"])),
                  ("Contract documents", ", ".join(f"{d['id']} ({d['filename']}, sha256 {d['sha256'][:12]}…)" for d in contract_docs) or "None uploaded")]))

    s.append(Paragraph("4. Financial records", H2))
    ms_name = {m["id"]: m["name"] for m in rec["milestones"]}
    rows = [["ID", "Type", "Date", "Amount", "Milestone", "Reference / source"]]
    for f in rec["financial_records"]:
        rows.append([f["id"], f["record_type"].replace("_", " "), f["record_date"], _money(cur, f["amount"]),
                     ms_name.get(f["milestone_id"], "— (unlinked)") if f["record_type"] in ("payment", "disbursement") else ms_name.get(f["milestone_id"], "—"),
                     f"{f['reference']} {('· ' + f['source_document_id']) if f['source_document_id'] else ''}"])
    s.append(_table(rows, [20 * mm, 24 * mm, 19 * mm, 27 * mm, 36 * mm, 48 * mm]))
    s.append(Spacer(1, 3))
    s.append(Paragraph(f"Disbursed {_money(cur, fn['disbursed'])}. Scheduled value of reported work {_money(cur, fn['schedule_value_reported'])}; "
                       f"of observed work {_money(cur, fn['schedule_value_observed'])}; of verified work {_money(cur, fn['schedule_value_verified'])}. "
                       + _e(fn["note"]), SMALL))

    g = st["release_gate"]
    s.append(Paragraph("Payment release gate (recommendation)", H2))
    s.append(Paragraph(f"Paid ahead of verified work: <b>{_money(cur, g['paid_ahead_of_verified'])}</b>. Paid ahead of independent "
                       f"field observation: <b>{_money(cur, g['paid_ahead_of_observed'])}</b>. Evidence-backed release available now: "
                       f"<b>{_money(cur, g['recommended_release'])}</b>. Claims on hold: {_money(cur, g['held_claims'])}.", BODY))
    rows = [["#", "Milestone", "Decision", "Claimed", "Verified", "Paid", "Release now", "Blockers"]]
    for r in g["milestones"]:
        if r["status"] == "not_scheduled":
            continue
        rows.append([r["seq"], r["name"], r["status"].replace("_", " ").upper(), f"{r['claimed_value']:,.0f}", f"{r['verified_value']:,.0f}",
                     f"{r['paid']:,.0f}", f"{r['recommended_release']:,.0f}",
                     "; ".join(f"{b['text'][:60]}{'…' if len(b['text']) > 60 else ''} ({b['ref']})" for b in r["blockers"][:3]) or "—"])
    s.append(_table(rows, [7 * mm, 30 * mm, 17 * mm, 20 * mm, 20 * mm, 20 * mm, 18 * mm, 42 * mm]))
    s.append(Paragraph(_e(g["note"]), SMALL))

    s.append(Paragraph("5-7. Milestone status: reported, observed and verified progress", H2))
    rows = [["#", "Milestone", "Weight", "Reported", "Observed", "Verified", "Paid / scheduled", "Outstanding evidence"]]
    for m in st["milestones"]:
        rows.append([m["seq"], f"{m['name']} ({m['id']})", f"{m['weight_pct']:.0f}%", _pct(m["reported_pct"]),
                     f"{_pct(m['observed_pct'])} {m['observed_ref'] or ''}", f"{_pct(m['verified_pct'])} {m['verified_ref'] or ''}",
                     f"{m['paid_amount']:,.0f} / {m['payment_amount']:,.0f}", "; ".join(m["outstanding_evidence"]) or "—"])
    s.append(_table(rows, [7 * mm, 37 * mm, 13 * mm, 15 * mm, 22 * mm, 22 * mm, 25 * mm, 33 * mm]))
    s.append(Paragraph(_e(pr["note"]), SMALL))

    s.append(Paragraph("8. Evidence references", H2))
    rows = [["ID", "Kind", "Milestone", "Submitter", "Claim / observation", "Location", "Status", "Files (sha256)"]]
    for e in rec["evidence"]:
        rows.append([e["id"], e["kind"].replace("_", " "), ms_name.get(e["milestone_id"], "—"), f"{e['submitter']} ({e['submitter_org']})",
                     _pct(e["claimed_pct"]) + " claimed" if e["claimed_pct"] is not None else (_pct(e["observed_pct"]) + " observed" if e["observed_pct"] is not None else "—"),
                     f"{e['distance_from_site_m']:,.0f} m from site" if e["distance_from_site_m"] is not None else "no GPS",
                     e["status"].replace("_", " "), "; ".join(f"{f['document_id']} {f['sha256'][:10]}…" for f in e["files"]) or "—"])
    s.append(_table(rows, [18 * mm, 18 * mm, 24 * mm, 27 * mm, 20 * mm, 19 * mm, 18 * mm, 30 * mm]))
    s.append(Paragraph("GPS coordinates, device timestamps and photographs are evidence signals that require corroboration, not conclusive proof.", SMALL))

    s.append(Paragraph("9. Identified discrepancies", H2))
    if not rec["discrepancies"]:
        s.append(Paragraph("None recorded.", BODY))
    for d in rec["discrepancies"]:
        col = SEV.get(d["severity"], "#444")
        block = [Paragraph(f"<font color='{col}'><b>{d['severity'].upper()}</b></font> · <b>{_e(d['id'])}</b> · {_e(d['title'])}", BODY),
                 Paragraph(_e(d["description"]), BODY),
                 Paragraph(f"Category: {d['category'].replace('_', ' ')} · Detected by: {_e(d['detection_method'])} · Severity basis: {_e(d['severity_basis'])}", SMALL),
                 Paragraph(f"Evidence: {_e(', '.join(x for x in d['evidence_refs'] if x))} · Status: {d['status'].replace('_', ' ')}"
                           + (f" · Assigned: {_e(d['assignee'])}" if d["assignee"] else "")
                           + (f" · Resolution: {_e(d['resolution_notes'])}" if d["resolution_notes"] else ""), SMALL),
                 Spacer(1, 5)]
        s.append(KeepTogether(block))

    s.append(Paragraph("10. Human verification decisions", H2))
    rows = [["Decision ID", "Evidence", "Reviewer", "Decision", "Verified %", "Date", "Notes"]]
    for e in rec["evidence"]:
        for d in e["decisions"]:
            rows.append([d["id"], e["id"], d["reviewer"], d["decision"].replace("_", " "), _pct(d["verified_pct"]), (d["created_at"] or "")[:10], d["notes"]])
    s.append(_table(rows, [19 * mm, 19 * mm, 26 * mm, 22 * mm, 15 * mm, 18 * mm, 55 * mm]) if len(rows) > 1 else Paragraph("No decisions recorded yet.", BODY))

    s.append(Paragraph("11. Handover status", H2))
    s.append(Paragraph(f"Status: <b>{p['handover_status'].replace('_', ' ')}</b>.", BODY))
    for h in rec["handovers"]:
        s.append(Paragraph(f"{h['id']}: handed to {_e(h['receiving_institution'])} on {h['handover_date']}; certificate {h['document_id'] or 'NOT UPLOADED'}; "
                           f"verified by {h['verified_by'] or 'not yet verified'}.", BODY))

    s.append(Paragraph("12. Utilisation findings", H2))
    if rec["utilisation_checks"]:
        for u in rec["utilisation_checks"]:
            s.append(Paragraph(f"{u['id']} ({u['check_date']}): {u['operational_status'].replace('_', ' ')}. {_e(u['observations'])} "
                               f"Maintenance: {_e(u['maintenance_issues']) or '—'}. Beneficiary feedback: {_e(u['beneficiary_feedback']) or '—'}", BODY))
    else:
        s.append(Paragraph("No post-completion utilisation evidence recorded.", BODY))

    if st["outstanding_evidence"]:
        s.append(Paragraph("Outstanding evidence", H2))
        for o in st["outstanding_evidence"]:
            s.append(Paragraph(f"• {_e(o['milestone'])} ({o['milestone_id']}): {_e(o['item'])}", BODY))

    s.append(PageBreak())
    s.append(Paragraph("Appendix: audit trail", H2))
    ch = rec["chain"]
    s.append(Paragraph(f"Audit chain integrity: <b>{'INTACT' if ch['intact'] else 'BROKEN at #' + str(ch.get('broken_at_seq'))}</b> "
                       f"({ch['checked']} events checked). Report generated by {_e(rec['generated_by'])} on {gen}.", BODY))
    rows = [["#", "Time (UTC)", "Actor", "Action", "Record"]]
    for a in rec["audit"]:
        rows.append([a["seq"], a["ts"][:19].replace("T", " "), a["actor"], a["action"], a["entity_id"]])
    s.append(_table(rows, [10 * mm, 30 * mm, 62 * mm, 44 * mm, 28 * mm]))

    doc.build(s, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()


# ---------------------------------------------------------------- payment decision memo (one page, to sign)

TONE_COLOR = {"stop": colors.HexColor("#8f1d1d"), "check": colors.HexColor("#9a6a06"), "go": colors.HexColor("#2f6b4f")}
DECISION = {"release": "RELEASE", "partial": "PART-RELEASE", "hold": "HOLD", "settled": "Settled", "not_due": "Not due",
            "not_scheduled": "No schedule"}


def _naira(cur, v) -> str:
    if v is None:
        return "—"
    sym = "N" if cur == "NGN" else f"{cur} "  # Helvetica has no naira sign
    return f"{sym}{v / 1e6:,.2f}m" if abs(v) >= 1e6 else f"{sym}{v:,.0f}"


def _qr(url: str, size):
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    q = QrCodeWidget(url)
    b = q.getBounds()
    dr = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    dr.add(q)
    return dr


def build_memo(rec: dict) -> bytes:
    p, st = rec["project"], rec["state"]
    cur, v, g, pr, fn = p["currency"], st["verdict"], st["release_gate"], st["progress"], st["finance"]
    buf = io.BytesIO()
    W = 178 * mm
    today = datetime.now().strftime("%d %b %Y")

    def page(c, d):
        c.saveState()
        c.setFont("Helvetica", 7)
        c.setFillColor(MUTED)
        c.drawString(16 * mm, 9 * mm, f"FieldProof payment decision memo · {p['ref']} · {rec['verification']['id']} · {today}")
        if p["is_simulated"]:
            c.setFillColor(ACCENT)
            c.setFont("Helvetica-Bold", 7.5)
            c.drawString(16 * mm, 289 * mm, "SIMULATED DATA - fictional demonstration project")
        c.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=13 * mm, bottomMargin=14 * mm,
                            title=f"{p['ref']} Payment decision memo", author="FieldProof")
    s = [Paragraph("PAYMENT DECISION MEMO", ParagraphStyle("k", parent=SMALL, textColor=ACCENT, fontName="Helvetica-Bold")),
         Paragraph(_e(p["name"]), ParagraphStyle("h", parent=H1, fontSize=15, leading=18)),
         Paragraph(f"{_e(p['ref'])} · {_e(p['location_name'])} · Contractor {_e(p.get('contractor') or '—')} · "
                   f"Funder {_e(p.get('funder') or '—')} · Prepared {today} by {_e(rec['generated_by'])}", SMALL),
         Spacer(1, 6)]

    tone = TONE_COLOR[v["tone"]]
    if v["paid_ahead_of_verified"] > 0:
        head = f"{_naira(cur, v['paid_ahead_of_verified'])} has been paid for work nobody independent has confirmed."
    elif v["recommended_release"] > 0:
        head = f"{_naira(cur, v['recommended_release'])} of verified, unpaid work can be released."
    else:
        head = "Payments made so far are covered by verified work."
    verdict = Table([[Paragraph(f"<font color='white'><b>{_e(v['label'].upper())}</b></font>", BODY),
                      Paragraph(f"<b>{_e(head)}</b><br/>Contractor says {_pct(pr['reported_pct'])} · inspector saw {_pct(pr['observed_pct'])} · "
                                f"verified {_pct(pr['verified_pct'])} · paid {_naira(cur, fn['disbursed'])} "
                                f"({_pct(fn['disbursed_pct_of_contract'])} of contract)", BODY)]],
                    colWidths=[44 * mm, W - 44 * mm])
    verdict.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), tone), ("BOX", (0, 0), (-1, -1), 1, tone),
                                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    s += [verdict, Spacer(1, 6)]

    figs = Table([["Recommended to release now", "Claims held (not yet evidence-backed)", "Paid ahead of verified work"],
                  [_naira(cur, g["recommended_release"]), _naira(cur, g["held_claims"]), _naira(cur, g["paid_ahead_of_verified"])]],
                 colWidths=[W / 3] * 3)
    figs.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica", 7.3), ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
                              ("FONT", (0, 1), (-1, 1), "Helvetica-Bold", 12.5), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                              ("LINEBEFORE", (1, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    s += [figs, Paragraph("Milestone by milestone", H2)]

    rows = [["Milestone", "Decision", "Claimed", "Verified", "Paid", "Release now", "Main reason"]]
    for r in g["milestones"]:
        if r["status"] == "not_scheduled":
            continue
        why = r["blockers"][0]["text"] + (f" (+{len(r['blockers']) - 1} more)" if len(r["blockers"]) > 1 else "") if r["blockers"] else r["reason"]
        rows.append([f"{r['seq']}. {r['name']}", DECISION.get(r["status"], r["status"]), _naira(cur, r["claimed_value"]),
                     _naira(cur, r["verified_value"]), _naira(cur, r["paid"]),
                     _naira(cur, r["recommended_release"]) if r["recommended_release"] else "—", why])
    t = _table(rows, [36 * mm, 18 * mm, 17 * mm, 17 * mm, 17 * mm, 17 * mm, W - 122 * mm])
    s.append(t)

    s.append(Paragraph("What the recommendation rests on", H2))
    basis = [f"Latest independent inspection: {_e((rec['last_inspection'] or '')[:10] or 'none on record')}",
             f"Evidence in: {st['measures']['evidence_completeness']['satisfied']}/{st['measures']['evidence_completeness']['required']} required items",
             "Only human-verified work supports a release; contractor claims alone support nothing."]
    if rec["serious"]:
        basis.append("Serious open issues: " + "; ".join(f"{d['id']} ({d['severity']}) {d['title']}" for d in rec["serious"][:3])
                     + (f"; and {len(rec['serious']) - 3} more" if len(rec["serious"]) > 3 else ""))
    s.append(Paragraph("<br/>".join("&bull; " + _e(b) for b in basis), BODY))

    s.append(Paragraph("Decision (tick one)", H2))
    box = "[&nbsp;&nbsp;&nbsp;]"
    rel = g["recommended_release"]
    choices = [Paragraph(f"{box}&nbsp; Approve the recommended release of <b>{_naira(cur, rel)}</b>" if rel else
                         f"{box}&nbsp; Agree: release nothing now (no verified, unpaid work)", BODY),
               Paragraph(f"{box}&nbsp; Hold all payments until the next independent inspection", BODY),
               Paragraph(f"{box}&nbsp; Pay above the recommendation. Reason (recorded in the audit trail):", BODY),
               Spacer(1, 12)]
    sig = Table([["Reviewed by (name, role)", "Signature", "Date"], ["", "", ""],
                 ["Approved by (name, role)", "Signature", "Date"], ["", "", ""]],
                colWidths=[56 * mm, 44 * mm, 26 * mm], rowHeights=[9, 15, 11, 15])
    sig.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 7.3), ("TEXTCOLOR", (0, 0), (-1, -1), MUTED),
                             ("LINEABOVE", (0, 0), (-1, 0), 0.6, INK), ("LINEBELOW", (0, 1), (-1, 1), 0.6, INK),
                             ("LINEBELOW", (0, 3), (-1, 3), 0.6, INK), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    vv = rec["verification"]
    qr = [_qr(vv["url"], 30 * mm),
          Paragraph(f"<b>Check this memo is genuine:</b> scan, or open {_e(vv['url'])} and drop this PDF on the page. "
                    f"Memo ID {_e(vv['id'])}.", SMALL)]
    left = Table([[c] for c in choices] + [[sig]], colWidths=[130 * mm])
    left.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    right = Table([[x] for x in qr], colWidths=[44 * mm])
    right.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("BOX", (0, 0), (-1, -1), 0.6, LINE)]))
    tail = Table([[left, right]], colWidths=[134 * mm, W - 134 * mm])
    tail.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    s.append(tail)
    s.append(Spacer(1, 4))
    s.append(Paragraph("A recommendation for a person to approve, based on the evidence on record. It is not a finding of misconduct.", SMALL))
    doc.build(s, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()

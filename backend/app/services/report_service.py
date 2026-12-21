"""월간 경영 보고서 생성 + PDF 출력."""
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from ..config import DATA_DIR
from ..models import (
    AnalysisResult, AuditLog, Company, Decision, FollowUp, FinancialMonthly,
    MarketSeries, NewsItem, Notification, NotificationDelivery,
    NotificationSetting, Report, RiskAlert,
)
from ..utils import company_or_common, fmt_krw, month_range, prev_month
from .analysis_engine import compute_kpis

REPORT_DIR = DATA_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger(__name__)

DISCLAIMER = "본 보고서는 내부 경영 검토용 데모 문서이며 회계 감사 또는 공식 재무제표를 대체하지 않습니다."

_CASH_SCENARIOS = ("confirmed", "base", "investment")


def _cash_view(entry):
    e = entry or {}
    v = e.get("value") or {}
    return {"status": e.get("status"), "period": e.get("period"),
            "weekly_balance": v.get("weekly"), "weekly_flows": v.get("weekly_flows"),
            "minimum_balance": v.get("minimum_balance"),
            "first_cash_shortage": v.get("first_cash_shortage"),
            "first_below_minimum": v.get("first_below_minimum"),
            "required_liquidity": v.get("required_liquidity")}


def _shortage_view(scenario):
    s = scenario or {}
    first = s.get("first_shortage") or {}
    return {"first_shortage_date": first.get("date"),
            "first_shortage_qty": first.get("shortage_qty"),
            "maximum_shortage_qty": s.get("maximum_shortage_qty"),
            "purchase_required_qty": s.get("purchase_required_qty")}


def _brief_from_summary(summary: dict, context: dict) -> dict:
    """build_management_analysis 결과에서 CEO 보고서용 압축본만 추출한다 (순수 함수).

    확정 실적(financial·sales·production)과 기준일 시점 전망(cash_flow·inventory)은
    각 항목의 status·as_of·period를 함께 보존해 프론트에서 구분 표시한다.
    """
    from .ai_analysis_context import _select_finance_events

    as_of = summary.get("as_of")

    def meta(name):
        e = summary.get(name) or {}
        return {"status": e.get("status"), "as_of": e.get("as_of"), "period": e.get("period")}

    fin_meta = meta("financial")
    fin = (summary.get("financial") or {}).get("value") or {}
    if fin:
        fin_meta["value"] = {k: fin.get(k) for k in (
            "revenue", "operating_profit", "operating_margin_percent", "net_income",
            "net_margin_percent", "revenue_mom_percent", "revenue_yoy_percent",
            "cost_growth_mom_percent", "debt_ratio_percent", "current_ratio_percent",
            "costs", "operating_profit_change_bridge", "trend", "customer_concentration")}

    sales_meta = meta("sales")
    sales = (summary.get("sales") or {}).get("value") or {}
    if sales:
        sales_meta["value"] = {k: sales.get(k) for k in (
            "monthly_confirmed", "planned_orders", "due_next_30_days", "customer_backlog",
            "product_orders", "delivery_monthly_punctuality", "delivery_schedule_weekly",
            "delivery_on_time")}

    inv_meta = meta("inventory")
    inv_meta["materials"] = [
        {"material_id": row.get("material_id"), "material_name": row.get("material_name"),
         "unit": row.get("unit"), "available_qty": row.get("available_qty"),
         "safety_stock_qty": row.get("safety_stock_qty"),
         "safety_shortage_qty": row.get("safety_shortage_qty"),
         "lead_days": row.get("lead_days"),
         "confirmed": _shortage_view((row.get("scenarios") or {}).get("confirmed")),
         "all_planned": _shortage_view((row.get("scenarios") or {}).get("all_planned"))}
        for row in (summary.get("inventory") or {}).get("value") or []]

    prod_meta = meta("production")
    prod = (summary.get("production") or {}).get("value") or {}
    if prod:
        prod_meta["value"] = {"latest_completed_month": prod.get("latest_completed_month"),
                              "monthly": prod.get("monthly"),
                              "material_shortage_risks": prod.get("material_shortage_risks")}

    liq_meta = meta("liquidity")
    liq = (summary.get("liquidity") or {}).get("value") or {}
    if liq:
        liq_meta["value"] = {"receivables": (liq.get("receivables") or {}).get("totals"),
                             "payables": (liq.get("payables") or {}).get("totals")}

    external = summary.get("external_environment") or {}
    news = external.get("news_analysis") or {}
    finance_events = {"status": news.get("status"), "period": news.get("period"),
                      "events": [], "candidate_count": 0, "selected_count": 0, "dropped_count": 0}
    if news.get("events") and as_of:
        try:
            selected, candidates, dropped, _used = _select_finance_events(news["events"], context, as_of)
            finance_events.update({"events": selected, "candidate_count": candidates,
                                   "selected_count": len(selected), "dropped_count": dropped})
        except Exception as exc:
            logger.warning("보고서용 Finance 사건 선별 실패 (%s)", type(exc).__name__)
            finance_events["status"] = "error"
    indicators = [{"id": i.get("id"), "name": i.get("name"), "value": i.get("value"),
                   "unit": i.get("unit"), "observation_date": i.get("observation_date"),
                   "status": i.get("status"), "age_days": i.get("age_days")}
                  for i in external.get("related_indicators") or []]

    goals = ((context.get("settings") or {}).get("goals") or {})
    return {"as_of": as_of, "erp_snapshot_as_of": summary.get("erp_snapshot_as_of"),
            "erp_status": (summary.get("erp_source") or {}).get("status"),
            "minimum_operating_cash": (goals.get("minimum_operating_cash") or {}).get("value"),
            "detected_risks": summary.get("detected_risks") or [],
            "financial": fin_meta, "sales": sales_meta, "inventory": inv_meta,
            "production": prod_meta, "liquidity": liq_meta,
            "cash_flow": {s: _cash_view((summary.get("cash_flow") or {}).get(s)) for s in _CASH_SCENARIOS},
            "external": {"status": external.get("status"), "indicators": indicators,
                         "exchange_rates": external.get("exchange_rates"),
                         "finance_events": finance_events}}


def _management_brief(db: Session, company_id: int) -> dict | None:
    """Phase 1~3 경영 분석 결과를 조회해 보고서용 압축본을 만든다. 실패 시 None."""
    from ..models import User
    from .analysis_context import build_analysis_context
    from .management_analysis import build_management_analysis
    try:
        user = (db.query(User).filter(User.company_id == company_id, User.is_active.is_(True))
                .order_by(User.id).first())
        if not user:
            return None
        return _brief_from_summary(build_management_analysis(db, user),
                                   build_analysis_context(db, company_id))
    except Exception as exc:
        logger.warning("월간 보고서용 경영 분석 조회를 건너뜁니다 (기업 %s, %s)",
                       company_id, type(exc).__name__)
        return None


def build_report_content(db: Session, company_id: int, period: str) -> dict:
    company = db.get(Company, company_id)
    kpis = compute_kpis(db, company_id)
    month = period if period else (kpis.get("month") or month_range(1)[0])

    fin = (
        db.query(FinancialMonthly)
        .filter(FinancialMonthly.company_id == company_id, FinancialMonthly.month == month)
        .first()
    )
    prev_f = (
        db.query(FinancialMonthly)
        .filter(FinancialMonthly.company_id == company_id, FinancialMonthly.month == prev_month(month))
        .first()
    )

    news = (
        db.query(NewsItem)
        .filter(company_or_common(NewsItem.company_id, company_id))
        .order_by(NewsItem.published_at.desc())
        .limit(8)
        .all()
    )
    analyses = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.company_id == company_id)
        .order_by(AnalysisResult.created_at.desc())
        .limit(6)
        .all()
    )
    alerts = (
        db.query(RiskAlert)
        .filter(RiskAlert.company_id == company_id)
        .order_by(RiskAlert.created_at.desc())
        .limit(10)
        .all()
    )
    decisions = (
        db.query(Decision)
        .filter(Decision.company_id == company_id, Decision.deleted_at.is_(None))
        .order_by(Decision.updated_at.desc())
        .limit(10)
        .all()
    )
    followups = (
        db.query(FollowUp)
        .filter(FollowUp.company_id == company_id, ~FollowUp.decision.has(Decision.deleted_at.is_not(None)))
        .order_by(FollowUp.updated_at.desc())
        .limit(10)
        .all()
    )

    def delta(cur, old):
        if not cur or not old:
            return None
        return round((cur - old) / abs(old) * 100, 1) if old else None

    return {
        "period": month,
        "generated_at": datetime.utcnow().isoformat(),
        "disclaimer": DISCLAIMER,
        "is_demo": True,
        "company": {
            "name": company.name if company else "",
            "industry": company.industry if company else "",
            "size": company.size if company else "",
        },
        "kpi_summary": {
            "revenue": kpis.get("revenue"),
            "operating_profit": kpis.get("operating_profit"),
            "op_margin": kpis.get("op_margin"),
            "revenue_yoy": kpis.get("revenue_yoy"),
            "op_margin_yoy": kpis.get("op_margin_yoy"),
            "fx_latest": kpis.get("fx_latest"),
        },
        "monthly_financial": {
            "month": month,
            "revenue": fin.revenue if fin else None,
            "operating_profit": fin.operating_profit if fin else None,
            "revenue_mom_pct": delta(fin.revenue if fin else None, prev_f.revenue if prev_f else None),
            "op_mom_pct": delta(fin.operating_profit if fin else None, prev_f.operating_profit if prev_f else None),
            "raw_material_cost": fin.raw_material_cost if fin else None,
            "labor_cost": fin.labor_cost if fin else None,
        },
        "market": {
            "fx_mom_pct": kpis.get("fx_mom_pct_series"),
            "negative_news": kpis.get("negative_news_count"),
        },
        "management": _management_brief(db, company_id),
        "top_news": [
            {"title": n.title, "category": n.category, "sentiment": n.sentiment,
             "importance": n.importance, "source": n.source,
             "published_at": n.published_at.isoformat() if n.published_at else ""}
            for n in news[:5]
        ],
        "analyses": [
            {"type": a.analysis_type, "title": a.title, "summary": a.summary,
             "status": a.status, "engine": a.engine}
            for a in analyses
        ],
        "alerts": [
            {"severity": a.severity, "category": a.category, "title": a.title, "status": a.status}
            for a in alerts
        ],
        "decisions": [
            {"title": (a.title if a else "직접 등록"), "status": d.status,
             "decision": d.decision, "assignee": d.assignee}
            for d in decisions for a in [
                db.get(AnalysisResult, d.analysis_result_id) if d.analysis_result_id else None
            ]
        ][:10],
        "followups": [
            {"title": f.title, "status": f.status, "assignee": f.assignee,
             "due_date": f.due_date}
            for f in followups
        ],
    }


def create_report(db: Session, company_id: int, period: str, user_name: str) -> Report:
    content = build_report_content(db, company_id, period)
    title = f"{content['company']['name']} {period} 월간 경영 보고서 (데모)"
    r = Report(company_id=company_id, period=period, title=title,
               content=content, created_by=user_name)
    db.add(r)
    db.flush()
    # PDF 즉시 생성 시도 (폰트 없으면 경로만 기록)
    try:
        pdf_path = render_pdf(content, r.id)
        r.pdf_path = pdf_path
    except Exception:
        r.pdf_path = ""
    return r


def _font_path() -> str | None:
    candidates = [
        r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\gulim.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def render_pdf(content: dict, report_id: int) -> str:
    from fpdf import FPDF

    class PDF(FPDF):
        def footer(self):
            self.set_y(-12)
            self.set_font("korean" if _font_path() else "helvetica", "", 8)
            self.cell(0, 8, f"dayribbon 데모 보고서 #{report_id} - 내부 검토용", align="C")

    pdf = PDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    font = _font_path()
    if font:
        pdf.add_font("korean", "", font)
        pdf.add_font("korean", "B", font)
        pdf.set_font("korean", "", 10)
    else:
        pdf.set_font("helvetica", "", 10)

    # write()는 커서가 마지막 줄 끝에 머물러 연속 호출 시 텍스트가 겹치므로
    # multi_cell(줄바꿈·커서 다음 줄 이동) 기반으로 출력한다.
    def w(t, h=5):
        # new_x=LMARGIN·new_y=NEXT — 출력 후 커서를 다음 줄 왼쪽으로 이동
        # (기본값은 셀 오른쪽 끝이라 연속 출력이 겹침)
        pdf.multi_cell(0, h, str(t), new_x="LMARGIN", new_y="NEXT")

    def heading(t):
        pdf.ln(1)
        w(t, 6)

    w(f"[데모] {content['company']['name']} 월간 경영 보고서")
    pdf.ln(2)
    w(f"기간: {content['period']}  |  생성일시: {content['generated_at'][:16].replace('T',' ')} UTC")
    pdf.ln(4)
    w(content["disclaimer"])
    pdf.ln(8)

    heading("■ 경영 요약 KPI")
    k = content["kpi_summary"]
    def kv(v, suffix=""):
        return f"{v}{suffix}" if v is not None else "-"

    w(f"- 매출: {fmt_krw(k['revenue'] or 0)} | 영업이익: {fmt_krw(k['operating_profit'] or 0)} | 영업이익률: {kv(k['op_margin'], '%')}")
    w(f"- 매출 전년동기: {kv(k['revenue_yoy'], '%')} | 영업이익률 전년동월: {kv(k['op_margin_yoy'], '%p')} | 환율: {k['fx_latest'] or '-'}")
    pdf.ln(4)

    m = content["monthly_financial"]

    def pct(v):
        return f"{v}%" if v is not None else "-"

    heading(f"■ {m['month']} 월별 재무 (전월 대비 매출 {pct(m['revenue_mom_pct'])}, 영업이익 {pct(m['op_mom_pct'])})")
    w(f"- 매출 {fmt_krw(m['revenue'] or 0)} / 영업이익 {fmt_krw(m['operating_profit'] or 0)}")
    w(f"- 원자재비 {fmt_krw(m['raw_material_cost'] or 0)} / 인건비 {fmt_krw(m['labor_cost'] or 0)}")
    pdf.ln(4)

    heading("■ 시장 환경")
    w(f"- 환율 전월 대비: {content['market']['fx_mom_pct']}% | 부정적 뉴스 {content['market']['negative_news']}건")
    pdf.ln(4)

    heading("■ 주요 뉴스")
    for n in content["top_news"]:
        w(f"- [{n['category']}/{n['sentiment']}] {n['title']} ({n['source']}, {n['published_at'][:10]})")
    pdf.ln(4)

    heading("■ 분석 결과 (분석 엔진 표기)")
    for a in content["analyses"]:
        w(f"- [{a['type']}] {a['title']} ({a.get('engine', '')}): {a['summary'][:120]}")
    pdf.ln(4)

    heading("■ 위험 알림 현황")
    if content["alerts"]:
        for a in content["alerts"]:
            w(f"- [{a['severity']}] {a['title']} ({a['status']})")
    else:
        w("- 없음")
    pdf.ln(4)

    mgmt = content.get("management") or {}
    if mgmt:
        heading(f"■ 탐지된 경영 위험 (분석 기준일 {mgmt.get('as_of') or '-'})")
        risks = mgmt.get("detected_risks") or []
        if risks:
            for r in risks[:8]:
                w(f"- [{r.get('severity')}] {r.get('subject') or r.get('title')} · 예상일 {r.get('expected_date') or '-'} · {r.get('scenario') or ''}")
        else:
            w("- 없음")
        pdf.ln(4)
        base = (mgmt.get("cash_flow") or {}).get("base") or {}
        if base.get("minimum_balance") is not None:
            heading("■ 13주 현금 전망 (기본 시나리오 · 미래 전망 자료)")
            w(f"- 91일 최저 잔액: {fmt_krw(base['minimum_balance'])} | 최초 현금 부족일: {base.get('first_cash_shortage') or '-'} | 최소 운영자금 미달일: {base.get('first_below_minimum') or '-'}")
            w(f"- 추가 필요 유동성: {fmt_krw(base.get('required_liquidity') or 0)} | 최소 운영자금 기준: {fmt_krw(mgmt.get('minimum_operating_cash') or 0)}")
            pdf.ln(4)
        finance_events = ((mgmt.get("external") or {}).get("finance_events") or {})
        events = finance_events.get("events") or []
        if events:
            heading(f"■ 주요 외부환경 사건 (선별 {finance_events.get('selected_count', len(events))}건 / 후보 {finance_events.get('candidate_count', len(events))}건)")
            for e in events[:6]:
                w(f"- {e.get('title')} ({e.get('event_date') or '-'})")
            pdf.ln(4)

    heading("■ 관리자 의사결정 및 후속 조치")
    for d in content["decisions"][:5]:
        w(f"- {d['title']} → {d['status']} {d['decision']}")
    for f in content["followups"][:5]:
        w(f"- 후속조치: {f['title']} [{f['status']}] 담당 {f['assignee']} 기한 {f['due_date']}")
    if not content["decisions"] and not content["followups"]:
        w("- 없음")

    pdf.ln(8)
    w("※ 본 문서는 등록된 데모 데이터 기반 자동 생성 문서이며, 법적 효력이 없습니다.")

    fname = f"report_{report_id}_{content['period']}.pdf"
    path = REPORT_DIR / fname
    pdf.output(str(path))
    return str(path)


def _report_email_body(content: dict, company_name: str = "") -> str:
    """월간 보고서 이메일 본문 — 저장 보고서 유형별로 구성한다.

    AI CEO 보고서(monthly_management)는 자체 구조(제목·총평·핵심 메시지)를
    사용하고, 규칙 기반 보고서는 기존 KPI·재무·알림 요약을 사용한다.
    """
    if (content or {}).get("report_type") == "monthly_management":
        rep = content.get("report") or {}
        es = rep.get("executive_summary") or {}
        lines = [rep.get("report_title") or f"{company_name} 월간 경영 보고서", ""]
        if rep.get("report_subtitle"):
            lines += [rep["report_subtitle"], ""]
        if es.get("headline"):
            lines += ["[핵심 판단]", es["headline"], ""]
        if es.get("overall_judgment"):
            lines += [es["overall_judgment"], ""]
        key_messages = es.get("key_messages") or []
        if key_messages:
            lines += ["[주요 메시지]"] + [f"- {m}" for m in key_messages[:5]] + [""]
        lines.append("전체 보고서(경영 분석·전략 실행 계획 포함)는 첨부 PDF 또는 월간 경영 보고서 메뉴에서 확인할 수 있습니다.")
        return "\n".join(lines)

    k = content.get("kpi_summary") or {}
    fin = content.get("monthly_financial") or {}
    lines = [
        f"{content['company']['name']} {content['period']} 월간 경영 보고서입니다.",
        "",
        "[경영 요약]",
    ]
    if k.get("revenue") is not None:
        lines.append(
            f"매출 {fmt_krw(k['revenue'])} / 영업이익 {fmt_krw(k.get('operating_profit') or 0)}"
            f" / 영업이익률 {k.get('op_margin')}%")
    if k.get("revenue_yoy") is not None:
        lines.append(f"매출 전년동월 대비 {k['revenue_yoy']}%")
    if fin.get("revenue_mom_pct") is not None:
        lines.append(f"매출 전월 대비 {fin['revenue_mom_pct']}%")
    if k.get("fx_latest"):
        lines.append(f"기준 환율 {k['fx_latest']}")
    if len(lines) == 3:
        lines.append("재무 데이터가 아직 등록되지 않았습니다.")

    alerts = content.get("alerts") or []
    open_alerts = [a for a in alerts if a.get("status") != "acknowledged"]
    lines += ["", f"[위험 알림] 미해결 {len(open_alerts)}건"]
    lines += [f"- [{a['severity']}] {a['title']}" for a in open_alerts[:5]]

    lines += [
        "",
        "전체 보고서는 첨부 PDF 또는 dayribbon 분기 경영 보고서 메뉴에서 확인할 수 있습니다.",
        "",
        content.get("disclaimer", ""),
    ]
    return "\n".join(lines)


def _base_pdf(report_id: int):
    """한글 폰트·바닥글이 설정된 FPDF와 출력 헬퍼 — 규칙/AI 렌더러 공용."""
    from fpdf import FPDF

    class PDF(FPDF):
        def footer(self):
            self.set_y(-12)
            self.set_font("korean" if _font_path() else "helvetica", "", 8)
            self.cell(0, 8, f"dayribbon 데모 보고서 #{report_id} - 내부 검토용", align="C")

    pdf = PDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    font = _font_path()
    if font:
        pdf.add_font("korean", "", font)
        pdf.add_font("korean", "B", font)
        pdf.set_font("korean", "", 10)
    else:
        pdf.set_font("helvetica", "", 10)

    def w(t, h=5):
        pdf.multi_cell(0, h, str(t), new_x="LMARGIN", new_y="NEXT")

    def heading(t):
        pdf.ln(1)
        w(t, 6)

    return pdf, w, heading


def render_management_pdf_bytes(content: dict, report_id: int,
                                period: str = "") -> bytes:
    """CEO 월간 경영 보고서(monthly_management)의 저장 content를 PDF로 출력한다.

    웹 화면과 동일한 저장 내용(총평·섹션·전시물·실행 계획·근거)을 구조화해 담는다.
    차트 시각화는 텍스트 제목·해설로 대체한다.
    """
    pdf, w, heading = _base_pdf(report_id)
    rep = content.get("report") or {}
    meta = content.get("metadata") or {}

    w(rep.get("report_title") or "월간 경영 보고서", 8)
    if rep.get("report_subtitle"):
        w(rep["report_subtitle"])
    pdf.ln(2)
    w(f"기간: {period or content.get('period') or ''}  |  "
      f"분석 기준: {meta.get('analysis_display_id') or '-'}  |  "
      f"엔진: {meta.get('generated_by') or '-'}")
    pdf.ln(4)

    es = rep.get("executive_summary") or {}
    if es:
        heading("■ 경영 총평")
        if es.get("headline"):
            w(es["headline"], 6)
        if es.get("overall_judgment"):
            w(es["overall_judgment"])
        for m in es.get("key_messages") or []:
            w(f"- {m}")
        issues = es.get("key_issues") or []
        if issues:
            pdf.ln(1)
            w("주요 경영 이슈", 6)
            for x in issues:
                if isinstance(x, dict):
                    w(f"- {x.get('title') or x.get('issue_id') or ''}: "
                      f"{x.get('problem') or ''} "
                      f"(규모: {x.get('scale') or '-'} / 시점: {x.get('timing') or '-'})")
                else:
                    w(f"- {x}")
        for label, items in (("기타 관찰 위험", es.get("key_risks")),
                             ("주요 성장 기회", es.get("growth_opportunities")),
                             ("CEO 의사결정 사항", es.get("ceo_decisions"))):
            if items:
                pdf.ln(1)
                w(label, 6)
                for v in items:
                    if isinstance(v, dict):
                        w(f"- {v.get('title') or v.get('decision') or ''} "
                          f"{v.get('timing') or v.get('rationale') or v.get('basis') or ''}")
                    else:
                        w(f"- {v}")
        pdf.ln(4)

    for s in rep.get("sections") or []:
        heading(f"■ {s.get('title') or s.get('section_id') or '섹션'}")
        if s.get("headline"):
            w(s["headline"], 6)
        if s.get("short_commentary"):
            w(s["short_commentary"])
        for p in s.get("key_points") or []:
            w(f"- {p}")
        for e in s.get("exhibits") or []:
            if e.get("title"):
                w(f"  · {e['title']}")
            if e.get("commentary"):
                w(f"    {e['commentary']}")
        pdf.ln(3)

    plans = rep.get("strategy_action_plan") or []
    if plans:
        heading("■ 전략 실행 계획")
        for p in plans:
            w(f"- [{p.get('priority') or '-'}] {p.get('problem') or ''}")
            for act in p.get("actions") or []:
                w(f"    · {act}")
            if p.get("department"):
                w(f"    담당: {p['department']} | 시기: {p.get('timing') or '-'}")
            if p.get("ceo_approval"):
                w(f"    CEO 결재 요청: {p['ceo_approval']}")
        pdf.ln(4)

    alt = rep.get("alternative_comparisons") or []
    if alt:
        heading("■ 의사결정 대안 비교")
        for a in alt:
            w(f"- {a.get('decision') or ''}")
            if a.get("recommendation"):
                w(f"    권고: {a['recommendation']}")
            for cond in a.get("conditions") or []:
                w(f"    조건: {cond}")
        pdf.ln(4)

    ev = rep.get("evidence_and_limits") or {}
    if ev.get("key_evidence"):
        heading("■ 근거")
        for e in ev["key_evidence"]:
            w(f"- {e}")
    if ev.get("inconsistencies"):
        heading("■ 자료 불일치")
        for e in ev["inconsistencies"]:
            w(f"- {e}")
    if ev.get("limitations"):
        heading("■ 한계·전제")
        for e in ev["limitations"]:
            w(f"- {e}")

    pdf.ln(6)
    w("※ 본 PDF는 저장된 CEO 월간 경영 보고서와 동일한 내용을 출력한 문서입니다.")
    return bytes(pdf.output())


def report_pdf_bytes(report: Report) -> bytes:
    """저장 보고서의 PDF 바이트 — content 유형에 맞는 렌더러로 생성한다.

    파일시스템 pdf_path가 유실돼도 저장된 content에서 항상 재생성할 수 있어
    Cloud Run 재시작·인스턴스 교체와 무관하게 첨부를 확보한다(AI·보고서 재생성 아님).
    """
    content = report.content or {}
    if content.get("report_type") == "monthly_management":
        return render_management_pdf_bytes(content, report.id, report.period or "")
    path = report.pdf_path if (report.pdf_path and os.path.exists(report.pdf_path)) \
        else render_pdf(content, report.id)
    with open(path, "rb") as f:
        return f.read()


def enqueue_report_email(db: Session, company: Company, report: Report) -> int:
    """저장된 보고서를 이메일 발송 큐에 등록한다. 등록 건수 반환.

    - attachment_path를 'report:{id}' 마커로 기록 — 발송 워커가 해당 보고서의
      저장 content에서 PDF를 렌더링해 첨부한다(파일 경로 의존 제거).
    - 동일 보고서+수신자의 pending/sent 발송 건이 있으면 건너뛴다.
    """
    from .delivery_service import _email_recipients, enqueue_delivery
    marker = f"report:{report.id}"
    queued = 0
    for addr in _email_recipients(db, company.id):
        dup = (db.query(NotificationDelivery)
               .filter(NotificationDelivery.company_id == company.id,
                       NotificationDelivery.channel == "email",
                       NotificationDelivery.address == addr,
                       NotificationDelivery.attachment_path == marker,
                       NotificationDelivery.status.in_(("pending", "sent")))
               .first())
        if dup:
            continue
        enqueue_delivery(db, company.id, "email", addr,
                         f"{company.name} {report.period} 월간 경영 보고서",
                         _report_email_body(report.content or {}, company.name),
                         attachment_path=marker)
        queued += 1
    return queued


def dispatch_monthly_reports(db: Session) -> list[Report]:
    """이전 달 월간 보고서의 자동 이메일 발송을 관리한다.

    - 해당 기간의 저장 보고서가 있으면 작성자와 무관하게 최신 1건을 재사용해
      발송한다 — 같은 월의 중복 보고서를 만들지 않는다.
    - 저장 보고서가 없을 때만 기존 자동 생성 경로(외부 AI 허용 시 AI, 아니면
      규칙 기반)로 생성한다. 이메일을 위해 별도 보고서를 만들지 않는다.
    - 실제 발송은 report:{id} 마커로 중복 차단된다(재시작 후에도 1회만).
    - 반환값은 이번 호출에서 새로 생성되거나 발송 큐에 적재된 보고서 —
      모든 건이 중복 차단된 재호출은 빈 목록이다.
    """
    period = (datetime.utcnow().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    out = []
    for c in db.query(Company).all():
        rep = (db.query(Report)
               .filter(Report.company_id == c.id, Report.period == period)
               .order_by(Report.created_at.desc(), Report.id.desc())
               .first())
        newly_created = rep is None
        if rep is None:
            # 해당 월의 검증된 완료 AI 분석이 있고 외부 AI가 허용되면 통합 AI 보고서를 생성하고,
            # 없거나 실패하면 기존 규칙 기반 자동 보고서를 생성한다(임의 분석은 사용하지 않는다).
            if getattr(c, "allow_external_ai", False):
                from .report_editor import generate_monthly_ai_report
                try:
                    rep, _ = generate_monthly_ai_report(db, c.id, period, "시스템 자동")
                except LookupError:
                    pass
                except ValueError as exc:
                    logger.warning("CEO 월간 보고서 자동 생성 조건 또는 검증 실패 (기업 %s, %s): %s — 규칙 기반(AI 미사용)으로 대체합니다.",
                                   c.id, period, exc)
                except Exception:
                    logger.exception("통합 AI 월간 보고서 자동 생성 실패 (기업 %s, %s) — 규칙 기반으로 대체합니다.",
                                     c.id, period)
            if rep is None:
                rep = create_report(db, c.id, period, "시스템 자동")
        st = (db.query(NotificationSetting)
              .filter(NotificationSetting.company_id == c.id).first())
        queued = 0
        if not st or st.email_enabled:
            queued = enqueue_report_email(db, c, rep)
        if newly_created or queued:
            out.append(rep)
    if out:
        db.flush()
    return out

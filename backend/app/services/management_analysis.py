"""공통 분석 서비스: 정책이 적용된 provider를 통해 원천을 읽는다."""
from datetime import date, timedelta
from fastapi import HTTPException
from ..models import Company, FinancialMonthly, Membership
from .analysis_context import build_analysis_context, data_metadata
from .erp_demo_provider import VersionedDemoERPProvider
from .management_calculations import cash_forecast, order_backlog, sales_report
from .management_financial import financial_report
from .management_operations import inventory_analysis, production_analysis, foreign_exposure_analysis
from .finance_market_provider import FinanceMarketProvider
from .management_sensitivity import integrated_impact_analysis


def _records(provider, db, user, area):
    rows = []
    offset = 0
    while True:
        result = provider.fetch(area, db, user, limit=500, offset=offset)
        rows.extend(result["records"])
        offset += len(result["records"])
        if offset >= result["pagination"]["total_filtered"]:
            return rows
        if not result["records"]:
            raise ValueError("ERP 페이지 조회가 진행되지 않습니다.")


def _build_core(db, user, requested_as_of=None, include_external=True):
    membership = db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first()
    if not membership:
        raise HTTPException(403, "활성 기업에 소속되어 있지 않습니다.")
    context = build_analysis_context(db, user.company_id)
    if context is None:
        raise ValueError("기업을 찾을 수 없습니다.")
    prefs = context["settings"]["data_preferences"]
    provider = None
    erp_status = "unavailable"
    erp_errors = {}
    try:
        provider = VersionedDemoERPProvider()
        provider.availability(db, user)
        erp_status = "available"
    except HTTPException as exc:
        if exc.status_code not in (403, 404):
            raise
    except (OSError, ValueError):
        erp_status = "error"
    as_of = requested_as_of or (provider.manifest["as_of_date"] if erp_status == "available" else date.today().isoformat())
    financial = {"status": "unavailable", "value": None, "as_of": as_of}
    if prefs.get("include_internal"):
        try:
            financial = financial_report(db, db.get(Company, user.company_id), as_of, prefs.get("allow_generated_data") is True)
        except (ValueError, TypeError, ArithmeticError):
            financial = {"status": "error", "value": None, "as_of": as_of}
    finance, sales = [], []
    external = {"status": "not_connected"}
    usdkrw, related_indicators = {}, []
    operations = {}
    if erp_status == "available":
        for area in ("cash_flow", "orders", "purchasing_inventory_bom", "production_quality_delivery", "lending_receivables_payables"):
            try:
                rows = _records(provider, db, user, area)
                if area == "cash_flow":
                    finance = rows
                elif area == "orders":
                    sales = rows
                else:
                    operations[area] = rows
            except (OSError, ValueError, KeyError, HTTPException):
                erp_errors[area] = "error"
    grouped = {}
    for row in finance + sales + [row for rows in operations.values() for row in rows]:
        grouped.setdefault(row["dataset_id"], []).append(row)
    if (financial.get("value") and financial["value"]["net_income"] is None
            and erp_status == "available" and as_of >= provider.manifest["as_of_date"]):
        month = financial["period"]["from"][:7]
        internal = db.query(FinancialMonthly).filter_by(company_id=user.company_id, month=month).first()
        for item in grouped.get("income_statement_supplement", []):
            if (internal and item.get("period") == month and item.get("internal_financial_record_id") == internal.id
                    and item.get("internal_revenue_reference_krw") == internal.revenue
                    and item.get("internal_operating_profit_reference_krw") == internal.operating_profit):
                components = [item.get("other_nonoperating_income_demo_krw"), item.get("interest_expense_demo_krw"), item.get("income_tax_demo_krw")]
                if all(v is not None for v in components):
                    net = internal.operating_profit + components[0] - components[1] - components[2]
                    financial["value"]["net_income"] = net
                    financial["value"]["net_margin_percent"] = net / internal.revenue * 100 if internal.revenue else None
                    financial["source_categories"] = ["INTERNAL", "ERP"]
                    financial["source_ref"].append("income_statement_supplement")
                    financial["generated_data"] = True
                    financial["limitations"].append("순이익에 ERP 시연 비영업·이자·세금 사용")
                break
    minimum = context["settings"]["goals"]["minimum_operating_cash"]["value"]
    common = data_metadata("ERP", "경영 분석", "demo_erp", True, "calculated", "available", unit="KRW", currency="KRW")
    def result(metric, value, status, unit, basis, limits):
        return {"company_id": user.company_id, "metric": metric, "value": value,
                **common, "generated_data": True if value is not None else None,
                "unit": unit, "status": status, "as_of": as_of,
                "period": {"from": as_of, "to": as_of}, "calculation_basis": basis,
                "assumptions": [], "source_ref": metric, "limitations": limits}
    cash = {}
    for scenario in ("confirmed", "base", "investment"):
        value = None
        status = erp_errors.get("cash_flow", erp_status if erp_status == "error" else "unavailable")
        try:
            if "cash_flow_events" in grouped and as_of == provider.manifest["as_of_date"]:
                value = cash_forecast(grouped.get("cash_accounts", []), grouped["cash_flow_events"], as_of, minimum, scenario)
                status = "partial" if value is not None else "unavailable"
        except (ValueError, KeyError, TypeError):
            status = "error"
        cash[scenario] = result("cash_" + scenario, value, status, "KRW", "원화 일말 거래 합계", ["외화 결제 미반영", "일중 잔액 미확인", "계좌 기준일에만 계산"])
        cash[scenario]["period"] = {"from": as_of, "to": (cash[scenario]["value"]["daily"][-1]["date"] if value is not None else None)}
        cash[scenario]["source_ref"] = ["cash_accounts", "cash_flow_events"]
        cash[scenario]["debt_schedules"] = grouped.get("debt_schedules", [])
        cash[scenario]["receivable_schedule"] = grouped.get("receivables", [])
        cash[scenario]["payable_schedule"] = grouped.get("payables", [])
        cash[scenario]["scheduled_obligations"] = grouped.get("scheduled_obligations", [])
        cash[scenario]["cash_flow_includes"] = sorted({e.get("source_type") for e in grouped.get("cash_flow_events", [])})
    backlog = None
    sales_value = None
    order_status = erp_errors.get("orders", erp_status if erp_status == "error" else "unavailable")
    try:
        # 기록된 잔량은 패키지 기준일 스냅샷이므로 다른 날짜에 소급 사용하지 않는다.
        if sales and as_of == provider.manifest["as_of_date"]:
            backlog = order_backlog(grouped.get("orders", []), grouped.get("order_lines"), as_of)
            sales_value = sales_report(grouped.get("orders"), grouped.get("order_lines"), grouped.get("deliveries"), as_of)
            order_status = "available" if backlog is not None and sales_value is not None else "partial"
    except (ValueError, KeyError, TypeError, ArithmeticError):
        order_status = "error"
    backlog_result = result("order_backlog", backlog, order_status, "contract_currency", "기준일 확정 잔량 × 계약단가", [])
    backlog_result["source_ref"] = ["orders", "order_lines"]
    backlog_result["currency"] = None
    sales_result = result("sales", sales_value, order_status, "mixed", "확정일·납품일 기준, 통화별 집계", ["환율 환산 없음", "고객별 수주 변화는 월별 수주로 제공"])
    sales_result["currency"] = None
    sales_result["source_ref"] = ["orders", "order_lines", "deliveries"]
    extra = {}
    specs = (
        ("inventory", "purchasing_inventory_bom", inventory_analysis, ["purchasing_inventory_bom", "production_quality_delivery", "orders"], ["예약 배분과 계획 생산은 시연 가정", "구매 필요량은 안전재고 보충 미포함"]),
        ("production", "production_quality_delivery", production_analysis, ["production_quality_delivery"], ["설비 가동률은 OEE가 아님", "생산능력 및 정확한 지연일 미확보"]),
        ("foreign_exposure", "lending_receivables_payables", foreign_exposure_analysis, ["lending_receivables_payables", "orders", "purchasing_inventory_bom"], ["환율 미적용", "헤지 후 순노출 미확인", "발주상 미래 채무는 회계상 확정 미지급금과 다름"]),
    )
    for name, area, calculate, dependencies, limits in specs:
        status = "unavailable"
        value = None
        if erp_status == "error" or any(dep in erp_errors for dep in dependencies):
            status = "error"
        elif erp_status == "available" and as_of == provider.manifest["as_of_date"] and all(dep == "orders" and sales or dep in operations for dep in dependencies):
            try:
                value = calculate(grouped, as_of)
                status = "partial" if value is not None else "unavailable"
            except (ValueError, KeyError, TypeError, ArithmeticError):
                status = "error"
        entry = result(name, value, status, "mixed", "원천 데이터 기준일 및 통화·단위별 계산", limits)
        entry["currency"] = None
        entry["source_ref"] = dependencies
        if value is not None:
            entry["period"] = {"from": as_of, "to": (date.fromisoformat(as_of) + timedelta(days=91)).isoformat()} if name != "production" else {"from": None, "to": as_of}
        extra[name] = entry
    integrated_impacts = integrated_impact_analysis(
        grouped, as_of, usdkrw, cash, extra.get("foreign_exposure", {}).get("value"),
        extra.get("inventory", {}).get("value"),
        context["settings"]["goals"]["minimum_operating_cash"]["value"], related_indicators)
    snapshot_as_of = provider.manifest["as_of_date"] if erp_status == "available" else None
    if snapshot_as_of and as_of != snapshot_as_of:
        for entry in [*cash.values(), backlog_result, sales_result, *extra.values()]:
            entry["limitations"].append(f"ERP 스냅샷 기준일 {snapshot_as_of}과 조회 기준일이 달라 계산할 수 없습니다.")
    return {"company_id": user.company_id, "as_of": as_of, "erp_snapshot_as_of": snapshot_as_of, "financial": financial, "cash_flow": cash, "sales": sales_result, "external_environment": external,
            "integrated_impacts": integrated_impacts, "order_backlog": backlog_result, **extra,
            "limitations": [], "_grouped": grouped, "_minimum": minimum}


def _external(company_profile, as_of):
    market_provider = FinanceMarketProvider()
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(market_provider.catalog, as_of),
                pool.submit(market_provider.exchange_rate, "USD/KRW", as_of),
                pool.submit(market_provider.market_catalog, as_of)]
        index_jobs = {market: pool.submit(market_provider.market_series, market, as_of, start=(date.fromisoformat(as_of) - timedelta(days=30)).isoformat()) for market in ("KOSPI", "KOSDAQ")}
        finance_catalog, rate_result, catalog_result = [job.result() for job in jobs]
        index_results = {market: job.result() for market, job in index_jobs.items()}
    company_profile = company_profile
    external_items = []
    for indicator in finance_catalog.get("indicators", []):
        external_items.append({**indicator, "generated_data": False,
                               "relatedness": market_provider.relevance(indicator, company_profile)})
    usdkrw = rate_result
    market_catalog = catalog_result
    market_catalog["assets"] = [{**asset, "relatedness": market_provider.relevance(asset, company_profile)}
                                for asset in market_catalog.get("assets", [])]
    market_catalog["related_assets"] = [asset for asset in market_catalog["assets"]
                                       if asset["relatedness"]["classification"] != "unconfirmed"]
    market_indices = []
    for market in ("KOSPI", "KOSDAQ"):
        item = index_results[market]
        latest = item.get("latest")
        market_indices.append({"id": market, "name": market, "value": latest.get("price") if latest else None,
                               "unit": item.get("unit"), "source": item.get("source"),
                               "observation_date": latest.get("time") if latest else None,
                               "frequency": item.get("resolution", "daily"), "status": item.get("status"),
                               "age_days": item.get("age_days"), "generated_data": False,
                               "relatedness": market_provider.relevance({"id": market}, company_profile)})
    related_indicators = [item for item in external_items
                          if item["relatedness"]["classification"] != "unconfirmed"]
    external_states = [x["status"] for x in external_items] + [usdkrw["status"], market_catalog["status"]] + [x["status"] for x in market_indices]
    finance_status = finance_catalog["status"] if finance_catalog["status"] != "available" else "partial" if any(x in {"timeout", "error", "unavailable", "stale"} for x in external_states) else "available"
    external = {"status": finance_status, "catalog": finance_catalog.get("indicators", []), "indicators": external_items,
                "related_indicators": related_indicators, "market_catalog": market_catalog,
                "market_indices": market_indices,
                "exchange_rates": [usdkrw], "news": {"status": "not_connected", "events": []},
                "source": "EXTERNAL", "provider": "Finance API", "generated_data": False,
                "limitations": ["Economic observations expose observation dates but not release dates or vintages; exact historical point-in-time reconstruction is unavailable.", "Stale values include their age and are not current real-time values.", "Foreign exchange conversion and combined market impact are not applied."]}
    return external, usdkrw, related_indicators


from copy import deepcopy
from collections import OrderedDict
from threading import RLock
from time import monotonic
from pathlib import Path
import json
from .. import config
from ..models import CompanyAnalysisSettings

_CORE_CACHE = OrderedDict()
_CORE_LOCK = RLock()


def build_management_analysis(db, user, requested_as_of=None, include_external=True, refresh=False):
    # ?? ?? ??? ?? ??? ?? ??? ????.
    if not db.query(Membership).filter_by(user_id=user.id, company_id=user.company_id).first():
        raise HTTPException(403, "?? ?? ??? ?????.")
    company = db.get(Company, user.company_id)
    settings = db.get(CompanyAnalysisSettings, user.company_id)
    signature = json.dumps({"company": {c.name: getattr(company, c.name) for c in company.__table__.columns},
                            "settings": {c.name: getattr(settings, c.name) for c in settings.__table__.columns} if settings else None}, default=str, sort_keys=True)
    from .erp_demo_provider import PACKAGE_DIR
    version = tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in PACKAGE_DIR.glob('*.json'))
    url = db.get_bind().url
    db_version = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in (Path(url.database), Path(str(url.database)+'-wal')) if p.is_file()) if url.drivername == 'sqlite' else ()
    key = (str(url), user.id, user.company_id, user.is_active, requested_as_of, signature, version, db_version, config.IS_PROD, config.DEMO_EVENTS_ENABLED)
    with _CORE_LOCK:
        cached = _CORE_CACHE.get(key)
        if not refresh and cached and monotonic() - cached[0] < 30:
            result = deepcopy(cached[1])
        else:
            result = _build_core(db, user, requested_as_of, False)
            _CORE_CACHE[key] = (monotonic(), deepcopy(result))
            actual_key = key[:4] + (result["as_of"],) + key[5:]
            _CORE_CACHE[actual_key] = _CORE_CACHE[key]
            while len(_CORE_CACHE) > 8:
                _CORE_CACHE.popitem(last=False)
    grouped = result.pop('_grouped')
    minimum = result.pop('_minimum')
    if include_external:
        if refresh:
            from .finance_market_provider import _shared_get
            _shared_get.cache_clear()
        profile = {c.name: getattr(company, c.name) for c in company.__table__.columns}
        external, rate, related = _external(profile, result['as_of'])
        result['external_environment'] = external
        result['integrated_impacts'] = integrated_impact_analysis(grouped, result['as_of'], rate, result['cash_flow'], result['foreign_exposure']['value'], result['inventory']['value'], minimum, related)
    return result

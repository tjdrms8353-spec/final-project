"""기간과 입력을 명시하는 경영 계산 함수. 외부 서비스 호출은 하지 않는다."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal


def cash_forecast(accounts, events, as_of, minimum_cash, scenario):
    """원화 계좌와 단일 현금 이벤트로 일말 잔액을 계산한다."""
    types = {"receivable", "payable", "debt_schedule", "debt_schedule_interest"}
    if scenario in {"base", "investment"}:
        types.add("obligation")
    if scenario == "investment":
        types.add("capex_plan")
    if scenario not in {"confirmed", "base", "investment"}:
        raise ValueError("지원하지 않는 현금 전망입니다.")
    if not accounts or any(a.get("currency") != "KRW" or a.get("available_balance") is None for a in accounts):
        return None
    keys = [e.get("aggregation_key") for e in events]
    if None in keys or len(keys) != len(set(keys)):
        raise ValueError("현금 거래 중복 또는 집계 키 누락")
    start = date.fromisoformat(as_of)
    deltas = defaultdict(int)
    for event in events:
        if event.get("source_type") not in types:
            continue
        if event.get("currency") != "KRW" or event.get("amount_krw") is None:
            raise ValueError("원화 현금 거래 금액 누락")
        if event.get("direction") not in {"inflow", "outflow"}:
            raise ValueError("현금 거래 방향 오류")
        day = date.fromisoformat(event["date"])
        if start < day <= start + timedelta(days=91):
            deltas[day] += event["amount_krw"] * (1 if event["direction"] == "inflow" else -1)
    balance = sum(a["available_balance"] for a in accounts)
    daily = []
    for offset in range(92):
        day = start + timedelta(days=offset)
        balance += deltas[day]
        daily.append({"date": day.isoformat(), "balance": balance})
    low = min(x["balance"] for x in daily)
    return {"daily": daily, "weekly": [daily[min(i + 6, 91)] for i in range(1, 92, 7)],
            "minimum_balance": low,
            "first_cash_shortage": next((x["date"] for x in daily if x["balance"] < 0), None),
            "first_below_minimum": next((x["date"] for x in daily if minimum_cash is not None and x["balance"] < minimum_cash), None),
            "required_liquidity": max(0, minimum_cash - low) if minimum_cash is not None else None}


def order_backlog(orders, lines, as_of):
    if not orders or lines is None:
        return None
    selected = {o["order_id"] for o in orders if o.get("confirmed") is True
                and o.get("status") != "cancelled" and o.get("confirmation_date")
                and o["confirmation_date"] <= as_of}
    totals = defaultdict(Decimal)
    for line in lines:
        if line.get("order_id") in selected:
            if line.get("remaining_qty") is None or line.get("unit_price") is None or not line.get("currency"):
                return None
            totals[line["currency"]] += Decimal(str(line["remaining_qty"])) * Decimal(str(line["unit_price"]))
    return {currency: float(value) for currency, value in totals.items()}


def sales_report(orders, lines, deliveries, as_of):
    if orders is None or lines is None or deliveries is None:
        return None
    end = (date.fromisoformat(as_of) + timedelta(days=30)).isoformat()
    indexed = {o["order_id"]: o for o in orders}
    confirmed = {k: o for k, o in indexed.items() if o.get("confirmed") is True
                 and o.get("status") != "cancelled" and o.get("confirmation_date")
                 and o["confirmation_date"] <= as_of}
    monthly, planned, due, customers = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    for order in indexed.values():
        currency, amount = order.get("currency"), order.get("total_amount")
        if not currency or amount is None:
            continue
        value = Decimal(str(amount))
        if order["order_id"] in confirmed:
            month = order["confirmation_date"][:7]
            monthly[(month, currency)] += value
            customers[(order.get("customer_id"), month, currency)] += value
        elif order.get("status") == "planned":
            planned[currency] += value
    for line in lines:
        order = confirmed.get(line.get("order_id"))
        if order and as_of < (order.get("promised_delivery_date") or "") <= end:
            if line.get("remaining_qty") is None or line.get("unit_price") is None or not line.get("currency"):
                return None
            due[line["currency"]] += Decimal(str(line["remaining_qty"])) * Decimal(str(line["unit_price"]))
    eligible = [d for d in deliveries if d.get("delivery_date") and d["delivery_date"] <= as_of
                and d.get("order_id") in indexed and indexed[d["order_id"]].get("promised_delivery_date")]
    on_time = sum(d["delivery_date"] <= indexed[d["order_id"]]["promised_delivery_date"] for d in eligible)
    def previous_month(month):
        year, m = map(int, month.split("-"))
        return f"{year - (m == 1):04d}-{12 if m == 1 else m - 1:02d}"
    customer_rows = []
    for (customer, month, currency), value in sorted(customers.items()):
        previous = customers.get((customer, previous_month(month), currency))
        customer_rows.append({"customer_id": customer, "month": month, "currency": currency,
                              "amount": float(value), "previous_month_amount": float(previous) if previous is not None else None,
                              "change_percent": float((value - previous) / abs(previous) * 100) if previous else None})
    return {"monthly_confirmed": [{"month": m, "currency": c, "amount": float(v)} for (m, c), v in sorted(monthly.items())],
            "planned_orders": {c: float(v) for c, v in planned.items()},
            "due_next_30_days": {c: float(v) for c, v in due.items()},
            "customer_monthly": customer_rows,
            "delivery_on_time": {"on_time": on_time, "count": len(eligible), "percent": on_time / len(eligible) * 100 if eligible else None}}

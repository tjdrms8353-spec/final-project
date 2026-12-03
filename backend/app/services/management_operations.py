"""ERP 원천에 기반한 구매·생산·외화 계산. 금액과 수량은 통화·단위별로 유지한다."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class ExchangeRateInput:
    """후속 Finance 연동에서 전달할 관측값. 이 단계에서는 환산하지 않는다."""
    value: Decimal | None = None
    currency_pair: str | None = None
    as_of: str | None = None
    observed_at: str | None = None
    source: str | None = None
    status: str = "unavailable"


def _d(value):
    if value is None:
        raise ValueError("필수 수량이 없습니다")
    return Decimal(str(value))


def _n(value):
    return float(value)


def _ratio(a, b):
    return float(a / b * 100) if b else None


def inventory_analysis(g, as_of):
    required = ("inventory", "materials", "bom", "purchase_orders", "receipts", "production_material_requirements", "production_plans", "order_lines", "orders")
    if any(k not in g for k in required):
        return None
    materials = {x["material_id"]: x for x in g["materials"]}
    plans = {x["plan_id"]: x for x in g["production_plans"]}
    lines = {x["order_line_id"]: x for x in g["order_lines"]}
    orders = {x["order_id"]: x for x in g["orders"]}
    bom = {(x["product_id"], x["material_id"]): x for x in g["bom"]}
    end = (date.fromisoformat(as_of) + timedelta(days=91)).isoformat()
    results = []
    for stock in g["inventory"]:
        mid = stock["material_id"]
        if stock.get("as_of") != as_of or mid not in materials:
            raise ValueError("재고 기준일 또는 자재 정보가 일치하지 않습니다")
        material = materials[mid]
        on_hand, reserved = _d(stock["on_hand_qty"]), _d(stock["reserved_qty"])
        available, safety = _d(stock["available_qty"]), _d(stock["safety_stock_qty"])
        if on_hand - reserved != available:
            raise ValueError("가용재고가 일치하지 않습니다")
        demands = [r for r in g["production_material_requirements"] if r["material_id"] == mid]
        for req in demands:
            plan = plans.get(req["plan_id"])
            entry = bom.get((req["product_id"], mid))
            if (not plan or not entry or req.get("unit") != stock["unit"] or entry.get("material_unit") != stock["unit"]
                    or _d(req["required_qty"]) != _d(plan["planned_qty"]) * _d(entry["usage_per_1000_products"]) / 1000
                    or not Decimal(0) <= _d(req.get("reserved_qty")) <= _d(req["required_qty"])):
                raise ValueError("BOM·계획·예약 수량이 일치하지 않습니다")
        if sum((_d(x.get("reserved_qty")) for x in demands), Decimal(0)) != reserved:
            raise ValueError("예약재고 연결 합계가 일치하지 않습니다")
        incoming = [r for r in g["receipts"] if r["material_id"] == mid and r.get("status") == "expected" and as_of < r.get("expected_date", "") <= end]
        open_pos, prices = [], []
        for po in g["purchase_orders"]:
            if po.get("material_id") != mid or po.get("order_date", "") > as_of:
                continue
            received = sum((_d(r.get("received_qty", 0)) for r in g["receipts"] if r.get("purchase_order_id") == po["purchase_order_id"] and r.get("received_date", "9999") <= as_of), Decimal(0))
            remain = _d(po["ordered_qty"]) - received
            if remain < 0:
                raise ValueError("발주 잔량 오류")
            if remain and po.get("status") not in {"cancelled"}:
                open_pos.append({"purchase_order_id": po["purchase_order_id"], "remaining_qty": _n(remain), "unit": po["unit"], "expected_receipt_date": po.get("expected_receipt_date"), "supplier_id": po.get("supplier_id")})
            prices.append({"purchase_order_id": po["purchase_order_id"], "date": po["order_date"], "unit_price": po.get("unit_price"), "currency": po.get("currency"), "unit": po.get("unit")})
        scenarios = {}
        for scope in ("confirmed", "all_planned"):
            changes = defaultdict(Decimal)
            for receipt in incoming:
                changes[receipt["expected_date"]] += _d(receipt["expected_qty"])
            selected = []
            for req in demands:
                plan = plans.get(req["plan_id"])
                if not plan or plan.get("linked_order_line_id") not in lines:
                    raise ValueError("생산계획 또는 주문 연결이 없습니다")
                line = lines[plan["linked_order_line_id"]]
                order = orders.get(line["order_id"])
                if not order:
                    raise ValueError("주문 연결이 없습니다")
                confirmed = order.get("confirmed") is True and bool(order.get("confirmation_date")) and order["confirmation_date"] <= as_of and order.get("status") != "cancelled"
                if scope == "confirmed" and not confirmed:
                    continue
                day = plan["week_start"]
                if as_of < day <= end:
                    changes[day] -= _d(req["required_qty"])
                    selected.append((req, plan, order, confirmed))
            balance = on_hand
            first = None
            trajectory = []
            for day, change in sorted(changes.items()):
                balance += change
                trajectory.append({"date": day, "balance": _n(balance)})
                if balance < 0 and first is None:
                    first = {"date": day, "shortage_qty": _n(-balance)}
            shortage = max(Decimal(0), -min([on_hand] + [_d(x["balance"]) for x in trajectory]))
            shortage_dates = {x["date"] for x in trajectory if x["balance"] < 0}
            pack = _d(material["purchase_pack_size"])
            if pack <= 0 or material.get("purchase_pack_unit") != stock.get("unit"):
                raise ValueError("구매 단위 환산 정보 부족")
            purchase = (shortage / pack).to_integral_value(rounding=ROUND_CEILING) * pack
            impacts = [{"requirement_id": r["requirement_id"], "work_order_id": r["work_order_id"], "plan_id": p["plan_id"], "order_id": o["order_id"], "order_line_id": p["linked_order_line_id"], "demand_date": p["week_start"], "order_due_date": o.get("promised_delivery_date"), "demand_status": "confirmed" if c else "planned", "delay_days": None}
                       for r, p, o, c in selected if p["week_start"] in shortage_dates]
            safety_top_up = max(Decimal(0), safety - min([on_hand] + [_d(x["balance"]) for x in trajectory]))
            scenarios[scope] = {"demand_qty": _n(sum((_d(r["required_qty"]) for r, _, _, _ in selected), Decimal(0))), "trajectory": trajectory, "first_shortage": first, "maximum_shortage_qty": _n(shortage), "safety_stock_top_up_qty": _n(safety_top_up), "purchase_required_qty": _n(purchase), "purchase_basis": {"first_shortage_qty": first["shortage_qty"] if first else 0, "maximum_shortage_qty": _n(shortage), "safety_stock_top_up_qty": _n(safety_top_up), "unrounded_purchase_qty": _n(shortage), "pack_size": _n(pack), "rounded_purchase_qty": _n(purchase), "includes_safety_stock": False}, "affected_work_orders": impacts, "assumption": "현재고 전체를 해당 시나리오에 사용하며 다른 수요에 예약된 재고의 전용 제한은 반영하지 않음"}
        results.append({"material_id": mid, "unit": stock["unit"], "purchase_unit": material["purchase_pack_unit"], "pack_size": _n(_d(material["purchase_pack_size"])), "on_hand_qty": _n(on_hand), "reserved_qty": _n(reserved), "available_qty": _n(available), "safety_stock_qty": _n(safety), "safety_shortage_qty": _n(max(Decimal(0), safety-available)), "open_purchase_orders": open_pos, "expected_receipts": incoming, "purchase_price_history": prices, "supplier_id": material.get("supplier_id"), "lead_days": material.get("supplier_lead_days"), "historical_inventory_quality": "error" if any(_d(x.get("opening_qty")) < 0 for x in g.get("inventory_opening", []) if x.get("material_id") == mid) else "not_checked", "historical_inventory_restrictions": ["음수 기초재고: 과거 재고 회전율 등 산출에 사용하지 않음"] if any(_d(x.get("opening_qty")) < 0 for x in g.get("inventory_opening", []) if x.get("material_id") == mid) else [], "scenarios": scenarios})
    return results


def production_analysis(g, as_of):
    if "production_history" not in g or "equipment_utilization" not in g:
        return None
    grouped = defaultdict(lambda: defaultdict(Decimal))
    for row in g["production_history"]:
        # 월말 전에 월 전체 결과를 실적으로 표시하지 않는다.
        if row["period"] >= as_of[:7]:
            continue
        bucket = grouped[row["product_id"]]
        for key in ("planned_qty", "produced_qty", "good_qty", "defect_qty"):
            bucket[key] += _d(row[key])
    products = []
    for product, values in sorted(grouped.items()):
        if values["good_qty"] + values["defect_qty"] != values["produced_qty"]:
            raise ValueError("양품·불량과 생산량이 불일치합니다")
        products.append({"product_id": product, **{k: _n(v) for k, v in values.items()}, "attainment_percent": _ratio(values["produced_qty"], values["planned_qty"]), "yield_percent": _ratio(values["good_qty"], values["produced_qty"]), "defect_percent": _ratio(values["defect_qty"], values["produced_qty"])})
    equipment = [x for x in g["equipment_utilization"] if x["period"] < as_of[:7]]
    run = sum((_d(x["run_hours"]) for x in equipment), Decimal(0))
    planned = sum((_d(x["planned_hours"]) for x in equipment), Decimal(0))
    future_plans = [{"plan_id": p["plan_id"], "product_id": p["product_id"], "week_start": p["week_start"], "planned_qty": p["planned_qty"], "unit": p.get("unit"), "work_order_id": p["work_order_id"], "linked_order_line_id": p.get("linked_order_line_id"), "scenario_status": p.get("scenario_status")} for p in g.get("production_plans", []) if p.get("week_start", "") > as_of]
    return {"products": products, "future_plans": future_plans, "equipment_run_hours": _n(run) if equipment else None, "equipment_planned_hours": _n(planned) if equipment else None, "equipment_utilization_percent": _ratio(run, planned), "oee": None}


def foreign_exposure_analysis(g, as_of, exchange_rate: ExchangeRateInput | None = None):
    if any(key not in g for key in ("foreign_exposures", "orders", "purchase_orders")):
        return None
    orders = {o["order_id"]: o for o in g["orders"]}
    purchases = {p["purchase_order_id"]: p for p in g["purchase_orders"]}
    totals = defaultdict(lambda: {"confirmed_receivable": Decimal(0), "planned_receivable": Decimal(0), "confirmed_payable": Decimal(0), "planned_payable": Decimal(0)})
    schedule = []
    weekly = defaultdict(Decimal)
    end = (date.fromisoformat(as_of) + timedelta(days=91)).isoformat()
    for row in g["foreign_exposures"]:
        kind = row.get("exposure_type", "")
        side = "receivable" if "receivable" in kind else "payable" if "payable" in kind else None
        if not side or not row.get("contract_currency"):
            raise ValueError("외화 계약 유형이나 통화가 없습니다")
        status = "planned" if "planned" in row.get("status", "") else "confirmed" if "confirmed" in row.get("status", "") else None
        if status is None:
            raise ValueError("외화 계약 상태가 확인되지 않습니다")
        amount = _d(row.get("amount_contract_currency"))
        currency = row["contract_currency"]
        if row.get("source_order_id"):
            order = orders.get(row["source_order_id"])
            if not order or order.get("currency") != currency or order.get("customer_id") != row.get("customer_id") or _d(order.get("total_amount")) != amount:
                raise ValueError("외화 매출 계약 연결이 일치하지 않습니다")
        elif row.get("purchase_order_id"):
            po = purchases.get(row["purchase_order_id"])
            if not po or po.get("currency") != currency or _d(po.get("amount_contract_currency")) != amount:
                raise ValueError("외화 구매 계약 연결이 일치하지 않습니다")
        else:
            raise ValueError("외화 계약 원천 참조가 없습니다")
        totals[currency][status + "_" + side] += amount
        settlement = row.get("expected_settlement_date") or ""
        if as_of < settlement <= end:
            offset = (date.fromisoformat(settlement) - date.fromisoformat(as_of)).days
            weekly[(currency, (offset - 1) // 7 + 1, status, side)] += amount
        schedule.append({"exposure_id": row["exposure_id"], "currency": currency, "amount": _n(amount), "side": side, "status": status, "settlement_date": row.get("expected_settlement_date"), "within_13_weeks": as_of < (row.get("expected_settlement_date") or "") <= end, "source_order_id": row.get("source_order_id"), "purchase_order_id": row.get("purchase_order_id"), "hedge_status": row.get("hedge_status")})
    summary = []
    for currency, values in sorted(totals.items()):
        summary.append({"currency": currency, **{k: _n(v) for k, v in values.items()}, "confirmed_gross_net": _n(values["confirmed_receivable"] - values["confirmed_payable"]), "planned_gross_net": _n(values["planned_receivable"] - values["planned_payable"]), "hedged_net": None})
    return {"currencies": summary, "settlements": schedule,
            "weekly_settlements": [{"currency": c, "week": w, "status": s, "side": side, "amount": _n(value)} for (c, w, s, side), value in sorted(weekly.items())],
            "exchange_rate_input": {**asdict(exchange_rate or ExchangeRateInput()), "value": str(exchange_rate.value) if exchange_rate and exchange_rate.value is not None else None},
            "exchange_rate_applied": False}

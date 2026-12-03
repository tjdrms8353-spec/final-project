"""Finance 시계열 프록시 응답을 분석 계약으로 정리한다."""
from datetime import date
import httpx
from functools import lru_cache
from time import monotonic
from copy import deepcopy

@lru_cache(maxsize=64)
def _shared_get(url, params, timeout, bucket):
    try:
        response = httpx.get(url, params=dict(params), timeout=timeout)
        if response.status_code == 404:
            return None, "unavailable"
        response.raise_for_status()
        return response.json(), "available"
    except httpx.TimeoutException:
        return None, "timeout"
    except (httpx.HTTPError, ValueError):
        return None, "error"


from ..config import FINANCE_API_BASE_URL


class FinanceMarketProvider:
    def __init__(self, base_url=None, timeout=2):
        self.base_url = (base_url or FINANCE_API_BASE_URL).rstrip("/")
        self.timeout = timeout
        self._catalog = None
        self._cache = {}

    def _get(self, path, params=None):
        if not self.base_url:
            return None, "unavailable"
        key = (path, tuple(sorted((params or {}).items())))
        if key in self._cache:
            return self._cache[key]
        try:
            result = deepcopy(_shared_get(f"{self.base_url}/api/finance/official-events/{path}", key[1], self.timeout, int(monotonic() // 60)))
            self._cache[key] = result
            return result
        except httpx.TimeoutException:
            return None, "timeout"
        except (httpx.HTTPError, ValueError):
            return None, "error"

    def catalog(self, as_of):
        payload, status = self._get("indicators")
        if status != "available":
            return {"status": status, "indicators": []}
        indicators = []
        for row in payload.get("indicators", []):
            observation_date = row.get("observation_date")
            observed_by_cutoff = bool(observation_date and observation_date[:10] <= as_of)
            if not observed_by_cutoff:
                detail = self.series(row.get("indicator_id"), as_of)
                prior = detail.get("latest")
                if prior:
                    row = {**row, "value": prior.get("value"), "observation_date": prior.get("time"),
                           "unit": detail.get("unit") or row.get("unit"),
                           "frequency": detail.get("frequency") or row.get("frequency"),
                           "source": detail.get("source") or row.get("source")}
                    observation_date = row["observation_date"]
                    observed_by_cutoff = True
            age_days = ((date.fromisoformat(as_of) - date.fromisoformat(observation_date[:10])).days
                        if observed_by_cutoff else None)
            frequency = row.get("frequency")
            stale_after = 10 if frequency == "daily" else 21 if frequency == "weekly" else 45 if frequency == "monthly" else 120 if frequency == "quarterly" else 14
            state = "stale" if age_days is not None and age_days > stale_after else "available" if observed_by_cutoff else "unavailable"
            item = {**row, "id": row.get("indicator_id"),
                    "name": row.get("name_ko") or row.get("name_en") or row.get("indicator_id"),
                    "observation_date": observation_date if observed_by_cutoff else None,
                    "value": row.get("value") if observed_by_cutoff else None,
                    "age_days": age_days, "status": state}
            if item.get("id") == "USD_KRW":
                item["source_unit"] = item.get("unit")
                item["unit"] = "KRW per USD"
            indicators.append(item)
        self._catalog = indicators
        return {"status": "available", "indicators": indicators}

    def market_catalog(self, as_of=None):
        payload, status = self._get("market-history/catalog")
        assets = payload.get("assets", []) if payload else []
        if as_of:
            for asset in assets:
                for interval in asset.get("intervals", {}).values():
                    last = interval.get("last")
                    age = (date.fromisoformat(as_of) - date.fromisoformat(last[:10])).days if last else None
                    interval["latest_observed_at"] = last
                    interval["age_days"] = age
                    interval["status"] = "stale" if age is not None and age > 10 else "available" if last else "unavailable"
        return {"status": status, "assets": assets}

    def market_series(self, market, as_of, start=None, interval="1d"):
        params = {"interval": interval, "end": as_of}
        if start:
            params["start"] = start
        payload, status = self._get(f"market-series/{market}", params)
        if status != "available":
            return {"market": market, "status": status, "points": [], "latest": None}
        points = [p for p in payload.get("points", []) if p.get("time") and p.get("price") is not None
                  and p["time"][:10] <= as_of[:10]
                  and (start is None or p["time"][:10] >= start[:10])]
        latest = points[-1] if points else None
        observed = latest.get("time")[:10] if latest else None
        age_days = (date.fromisoformat(as_of) - date.fromisoformat(observed)).days if observed else None
        state = "stale" if age_days is not None and age_days > 10 else "available" if latest else "unavailable"
        return {**payload, "status": state, "age_days": age_days, "points": points, "latest": latest}

    @staticmethod
    def relevance(item, company):
        """Conservative profile match; never equates benchmark prices to purchase prices."""
        direct_fields = ("products", "raw_materials", "key_customers", "key_suppliers")
        direct_terms = [str(value).strip().casefold() for field in direct_fields
                        for value in (company.get(field) if isinstance(company.get(field), list)
                                      else [company.get(field)]) if value]
        label = " ".join(str(item.get(k) or "") for k in ("id", "name", "category", "source")).casefold()
        exact = [term for term in direct_terms if len(term) >= 4 and "\ufffd" not in term and term in label]
        if exact:
            return {"classification": "direct", "evidence": exact,
                    "reason": "기업 프로필 항목과 지표 메타데이터가 직접 일치"}
        indicator_id = item.get("id") or item.get("indicator_id") or item.get("asset_id")
        industry = " ".join(str(company.get(k) or "") for k in ("industry", "sub_industry")).casefold()
        manufacturing = any(token in industry for token in ("\uC81C\uC870", "manufactur"))
        has_trade_countries = bool(company.get("export_countries") or company.get("import_countries"))
        has_fx_exposure = bool(company.get("fx_settlement_ratio"))
        if indicator_id == "USD_KRW" and has_fx_exposure:
            return {"classification": "direct", "evidence": [indicator_id],
                    "reason": "Company context has a configured foreign currency settlement share."}
        manufacturing_ids = {"KR_MANUFACTURING_PRODUCTION", "KR_EQUIPMENT_INVESTMENT_INDEX", "INDPRO"}
        if manufacturing and indicator_id in manufacturing_ids:
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "Manufacturing sector indicator; it is not company production or investment."}
        trade_ids = {"KR_EXPORTS_USD", "KR_IMPORTS_USD"}
        if has_trade_countries and indicator_id in trade_ids:
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "National trade total related to configured trade countries, not company trade."}
        macro_ids = {"KR_CPI_2020", "KR_PPI_2020", "KR_REAL_GDP_QOQ", "GDPC1",
                     "CUUR0000SA0", "CUUR0000SA0L1E", "PCEPILFE", "PPIFIS", "BAMLH0A0HYM2",
                     "KR_GOV_3Y", "KR_GOV_10Y", "KR_POLICY_RATE", "DFF", "UST_2Y", "UST_10Y"}
        if indicator_id in macro_ids and (manufacturing or has_trade_countries or has_fx_exposure):
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "Macroeconomic reference; not a company contract price, cost, or loan rate."}
        if indicator_id in {"KOSPI", "KOSDAQ", "SP500", "NASDAQ100"} and (manufacturing or has_trade_countries):
            return {"classification": "indirect", "evidence": [indicator_id],
                    "reason": "Broad market index, not company valuation or orders."}
        broad_terms = ("exchange", "currency", "fx", "interest", "rate", "yield", "inflation",
                       "commodity", "metal", "semiconductor", "manufactur", "industry", "index")
        matched = [term for term in broad_terms if term in label]
        if matched:
            return {"classification": "indirect", "evidence": matched,
                    "reason": "거시·산업 참고 지표이며 개별 계약 또는 구매가격을 뜻하지 않음"}
        return {"classification": "unconfirmed", "evidence": [],
                "reason": "기업 프로필과 직접 연결되는 근거 없음"}

    def series(self, indicator_id, as_of, start=None):
        payload, status = self._get(f"indicators/{indicator_id}/series")
        if status != "available":
            return {"status": status, "points": []}
        points = [p for p in payload.get("points", [])
                  if p.get("time") and p.get("value") is not None and (start is None or p["time"][:10] >= start[:10])
                  and p["time"][:10] <= as_of[:10]]
        latest = points[-1] if points else None
        frequency = payload.get("frequency")
        stale = False
        if latest:
            observed = date.fromisoformat(latest["time"][:10])
            cutoff = date.fromisoformat(as_of)
            stale = (cutoff-observed).days > (45 if frequency == "monthly" else 21 if frequency == "weekly" else 120 if frequency == "quarterly" else 10)
        return {"indicator_id": indicator_id, "status": "stale" if stale else "available" if latest else "unavailable",
                "unit": payload.get("unit"), "frequency": frequency, "source": payload.get("source"),
                "points": points, "latest": latest}

    def exchange_rate(self, pair, as_of):
        parts = pair.split("/")
        if len(parts) != 2 or any(len(part) != 3 for part in parts):
            return {"value": None, "currency_pair": pair, "as_of": as_of,
                    "observed_at": None, "source": None, "status": "unavailable"}
        base_currency, quote_currency = (part.upper() for part in parts)
        # Finance exposes currency pairs as economic indicator IDs such as USD_KRW.
        series = self.series(f"{base_currency}_{quote_currency}", as_of)
        point = series.get("latest")
        age_days = ((date.fromisoformat(as_of) - date.fromisoformat(point["time"][:10])).days
                    if point else None)
        return {"value": point.get("value") if point else None, "currency_pair": pair,
                "unit": f"{quote_currency} per {base_currency}", "source_unit": series.get("unit"), "as_of": as_of,
                "observed_at": point.get("time") if point else None,
                "source": series.get("source"), "frequency": series.get("frequency"),
                "age_days": age_days, "status": series.get("status", "unavailable")}

import React, { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import './Kpi.css'
import FinancialAnalysis from './FinancialAnalysis'

const TABS = [['overview', '종합 현황'], ['financial', '재무·수익성'], ['sales', '판매·수주'], ['inventory', '구매·재고'], ['production', '생산·품질'], ['liquidity', '자금·유동성']]
const requests = new Map()
function once(path, scope) {
  const key = `${scope}:${path}`
  if (!requests.has(key)) requests.set(key, api(path).finally(() => setTimeout(() => requests.delete(key), 1000)))
  return requests.get(key)
}
const number = (v, digits = 1) => v == null || !Number.isFinite(Number(v)) ? '미확보' : Number(v).toLocaleString('ko-KR', { maximumFractionDigits: digits })
const money = v => v == null ? '미확보' : `${number(Number(v) / 1e8, 2)}억원`
const percent = v => v == null ? '미확보' : `${number(v)}%`
const state = v => ({ available: '확보', partial: '일부 확보', unavailable: '미확보', error: '조회 오류' }[v] || '상태 미확인')

function GoalRow({ label, value, goal, unit }) {
  const target = goal?.value
  const lower = goal?.direction === 'lte'
  const ratio = value == null || target == null || Number(target) === 0 ? null : lower ? Number(value) === 0 ? null : Number(target) / Number(value) * 100 : Number(value) / Number(target) * 100
  const achieved = value != null && target != null ? lower ? Number(value) <= Number(target) : Number(value) >= Number(target) : null
  const display = v => unit === 'KRW' ? money(v) : percent(v)
  return <div className="kpage-goal"><strong>{label}</strong><span>{display(value)} <small>/ 목표 {target == null ? '미설정' : display(target)}</small></span><div className="kpage-track">{ratio != null && <i style={{ width: `${Math.min(100, Math.max(0, ratio))}%` }} />}</div><span>{achieved == null ? '판단 불가' : achieved ? '목표 충족' : '목표 미달'}{ratio != null ? ` · ${number(ratio)}%` : ''}</span></div>
}

export default function Kpi() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const tab = TABS.some(([key]) => key === params.get('tab')) ? params.get('tab') : 'overview'
  const [data, setData] = useState(null)
  const [context, setContext] = useState(null)
  const [error, setError] = useState('')
  const [contextError, setContextError] = useState(false)
  const [loading, setLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)
  const sequence = useRef(0)
  const selectedDate = params.get('as_of') || ''

  useEffect(() => {
    const id = ++sequence.current
    setLoading(true); setError('')
    const query = selectedDate ? `&as_of=${encodeURIComponent(selectedDate)}` : ''
    const path = `/api/management-analysis/summary?include_external=false${query}${refreshKey ? '&refresh=true' : ''}`
    once(path, user?.company_id).then(result => {
      if (id === sequence.current) setData(result)
    }).catch(e => { if (id === sequence.current) setError(e.message) }).finally(() => { if (id === sequence.current) setLoading(false) })
    once('/api/company/analysis-context', user?.company_id).then(result => { if (id === sequence.current) { setContext(result); setContextError(false) } }).catch(() => { if (id === sequence.current) setContextError(true) })
    return () => { sequence.current++ }
  }, [selectedDate, user?.company_id, refreshKey])

  const choose = (key, value) => { const next = new URLSearchParams(params); if (value) next.set(key, value); else next.delete(key); setParams(next) }
  const refresh = () => { requests.clear(); setRefreshKey(value => value + 1) }

  const visibleData = data?.company_id === user?.company_id ? data : null
  const f = visibleData?.financial?.value
  const cash = data?.cash_flow?.base?.value
  const sales = data?.sales?.value
  const inventory = data?.inventory?.value
  const production = data?.production?.value
  const goals = context?.settings?.goals || {}
  const products = production?.products || []
  const planned = products.reduce((n, p) => n + Number(p.planned_qty || 0), 0)
  const produced = products.reduce((n, p) => n + Number(p.produced_qty || 0), 0)
  const attainment = planned ? produced / planned * 100 : null
  const shortages = inventory?.filter(x => x.safety_shortage_qty > 0)
  const first = inventory?.map(x => ({ ...x, shortage: x.scenarios?.all_planned?.first_shortage })).filter(x => x.shortage).sort((a, b) => a.shortage.date.localeCompare(b.shortage.date))[0]
  const marginDiff = f?.operating_margin_percent != null && goals.operating_margin?.value != null ? f.operating_margin_percent - goals.operating_margin.value : null
  const topics = [
    { tab: 'financial', label: '재무·수익성', value: percent(f?.operating_margin_percent), sub: marginDiff == null ? '목표 비교 미확보' : `목표 대비 ${number(marginDiff)}%p`, status: data?.financial },
    { tab: 'sales', label: '판매·수주', value: money(data?.order_backlog?.value?.KRW), sub: `30일 계약 납기 ${money(sales?.due_next_30_days?.KRW)}`, status: data?.order_backlog },
    { tab: 'inventory', label: '구매·재고', value: shortages ? `${shortages.length}개 품목` : '미확보', sub: first ? `계획 수요 ${first.material_id} ${first.shortage.date} 부족` : inventory ? '계획 수요 기준 부족 없음' : '계획 수요 미확보', status: data?.inventory },
    { tab: 'production', label: '생산·품질', value: percent(attainment), sub: `설비 가동률 ${percent(production?.equipment_utilization_percent)}`, status: data?.production },
    { tab: 'liquidity', label: '자금·유동성', value: money(cash?.minimum_balance), sub: `추가 유동성 ${money(cash?.required_liquidity)}`, status: data?.cash_flow?.base },
  ]
  const items = []
  if (cash?.first_cash_shortage) items.push({ tab: 'liquidity', label: '현금 부족 예상', value: `${cash.first_cash_shortage} · 추가 ${money(cash.required_liquidity)}` })
  if (first) items.push({ tab: 'inventory', label: `${first.material_id} 계획 수요 부족 예상`, value: `${first.shortage.date} · ${number(first.shortage.shortage_qty)} ${first.unit}` })
  if (marginDiff != null && marginDiff < 0) items.push({ tab: 'financial', label: '영업이익률 목표 미달', value: `목표 대비 ${number(marginDiff)}%p` })

  return <div className="kpage">
    <header className="kpage-header"><div><h1>경영 KPI 분석</h1><p>{context?.company?.name || user?.company_name || '기업 정보 미확보'} · {context?.company?.industry || '업종 미확보'} · 완료 재무월 {data?.financial?.period?.from?.slice(0, 7) || '미확보'}</p></div><div className="kpage-controls"><label>분석 기준일<input type="date" value={selectedDate || data?.as_of || ''} onChange={e => choose('as_of', e.target.value)} /></label><button onClick={refresh}>새로고침</button></div></header>
    <nav className="kpage-tabs" aria-label="분석 분야">{TABS.map(([key, label]) => <button key={key} aria-current={tab === key ? 'page' : undefined} onClick={() => choose('tab', key)}>{label}</button>)}</nav>
    {loading && !data && <div className="kpage-panel">경영 분석을 불러오는 중입니다.</div>}
    {error && <div className="kpage-error">조회 오류: {error}{data && ' · 이전 결과를 표시합니다.'}</div>}
    {contextError && <div className="kpage-error">기업 목표 설정 조회 오류 · 목표 비교 불가</div>}
    {visibleData && <>
      <div className="kpage-caption">응답 기준일 {data.as_of} {selectedDate && selectedDate !== data.as_of && `· 요청 기준일 ${selectedDate}`} · 재무 {data.financial?.period?.from?.slice(0, 7) || '미확보'} 완료 월 {data.erp_snapshot_as_of && data.erp_snapshot_as_of !== data.as_of && `· ERP 스냅샷 ${data.erp_snapshot_as_of}: 선택 기준일과 달라 미확보`}</div>
      {tab === 'overview' ? <>
        <section className="kpage-brief"><div><small>경영 이슈 요약 · 계산 결과 기반</small><h2>{items.length ? '우선 확인할 경영 현황' : '확인 가능한 이슈가 없습니다'}</h2><p>미확보 분석은 위험 없음으로 판단하지 않습니다.</p></div><div className="kpage-brief-items">{items.slice(0, 3).map(item => <button key={item.tab} onClick={() => choose('tab', item.tab)}><strong>{item.label}</strong><span>{item.value} →</span></button>)}</div></section>
        <div className="kpage-section-head"><h2>분야별 핵심 지표</h2><span>선택하면 분야별 분석으로 이동</span></div><div className="kpage-topics">{topics.map(x => <button className="kpage-topic" key={x.tab} onClick={() => choose('tab', x.tab)}><span>{x.label} <b>↗</b></span><strong>{x.value}</strong><small>{x.sub}</small><small>{state(x.status?.status)} · {x.status?.generated_data === true ? '시연 데이터' : x.status?.generated_data === false ? '실제 데이터' : '출처 미확인'}</small></button>)}</div>
        <section className="kpage-panel"><h2>주요 목표 달성 현황</h2><div className="kpage-goals"><GoalRow label="매출액" value={f?.revenue} goal={goals.monthly_revenue} unit="KRW"/><GoalRow label="영업이익률" value={f?.operating_margin_percent} goal={goals.operating_margin} unit="%"/><GoalRow label="생산계획 달성률" value={attainment} goal={goals.production_attainment} unit="%"/><GoalRow label="납기 준수율" value={sales?.delivery_on_time?.percent} goal={goals.on_time_delivery} unit="%"/></div></section>
        <details className="kpage-panel"><summary>기타 표준 KPI 및 데이터 상태</summary><p>완료 월 기준으로 공통 엔진이 제공하는 순이익 {money(f?.net_income)} · 순이익률 {percent(f?.net_margin_percent)} · 전월 매출 성장률 {percent(f?.revenue_mom_percent)} · 전년 매출 성장률 {percent(f?.revenue_yoy_percent)} · 부채비율 {percent(f?.debt_ratio_percent)} · 유동비율 {percent(f?.current_ratio_percent)}</p><p>비용 증가율, 제조원가, 원자재 구매비, 재고 회전율, 수출입 및 외화 결제 비중은 기준 기간과 원천 검증 후 상세 탭에 연결합니다.</p></details>
      </> : tab === 'financial' ? <FinancialAnalysis financial={data.financial} goals={goals} riskThreshold={context?.settings?.risk_thresholds?.max_customer_concentration} /> : <section className="kpage-panel kpage-detail"><h2>{TABS.find(([key]) => key === tab)?.[1]}</h2><p>상세 분석은 다음 단계에서 연결합니다. 현재 공통 분석으로 확보된 대표 지표입니다.</p><strong>{topics.find(x => x.tab === tab)?.value}</strong><p>{topics.find(x => x.tab === tab)?.sub}</p><p>상태: {state(topics.find(x => x.tab === tab)?.status?.status)}</p></section>}
      <footer className="kpage-caption">내부 재무 · ERP 원천 기준 · {data.financial?.generated_data === true ? '시연 데이터 포함' : data.financial?.generated_data === false ? '내부 실제 데이터' : '내부 출처 미확인'} · 외부 금융·뉴스는 이 화면에서 조회하지 않습니다.</footer>
    </>}
  </div>
}

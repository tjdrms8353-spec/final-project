import React, { useEffect, useMemo, useState } from 'react'
import { api, fmtDate } from '../api'
import { Badge, Card, EmptyState, ErrorBox, Loading } from '../components/ui'

const tabs = [['events', '통합 사건'], ['articles', '전체 뉴스'], ['filings', '기업 공시'], ['policy', '경제·산업 정책']]
const pick = (obj, ...keys) => keys.map(k => obj?.[k]).find(v => v !== undefined && v !== null && v !== '')
const arr = value => Array.isArray(value) ? value : []
const records = data => arr(data?.events || data?.items || data?.results || data?.disclosures || data?.documents || data?.filings || data?.articles || data?.releases || data?.data)
const titleOf = x => pick(x, 'title', 'event_title', 'report_name', 'name', 'headline') || [x?.company_name, x?.filing_type].filter(Boolean).join(' · ') || '제목 없음'
const dateOf = x => pick(x, 'published_at', 'publication_date', 'issued_at', 'event_date', 'announcement_date', 'announced_at', 'date', 'filing_date', 'created_at')
const sourceUrl = x => pick(x, 'url', 'source_url', 'document_url', 'link', 'original_url')
const labelOf = x => pick(x, 'event_type', 'type', 'category', 'source')
const vals = v => Array.isArray(v) ? v.join(', ') : (typeof v === 'object' && v ? JSON.stringify(v) : v)
const normUrl = value => {
  try { const u = new URL(value); u.hash = ''; u.search = ''; return u.toString().replace(/\/$/, '').toLowerCase() } catch { return String(value || '').trim().replace(/\/$/, '').toLowerCase() }
}
const docKey = doc => {
  const id = pick(doc, 'document_id', 'doc_id', 'filing_id', 'article_id', 'release_id', 'id')
  const url = sourceUrl(doc)
  return id != null ? `id:${id}` : url ? `url:${normUrl(url)}` : null
}
const docKind = doc => {
  const v = String(pick(doc, 'document_type', 'source_type', 'kind', 'type', 'category', 'source', 'provider') || '').toLowerCase()
  if (/policy|정책|산업부|정부/.test(v)) return 'policy'
  if (/filing|disclosure|공시|opendart|sec/.test(v)) return 'filing'
  if (/news|article|뉴스|언론/.test(v)) return 'news'
  return 'other'
}
const directDocuments = (docs, eventId) => arr(docs).filter(doc => {
  const status = String(pick(doc, 'link_status', 'verification_status', 'review_status') || '').toLowerCase()
  if (status === 'pending_review' || status === 'pending' || status === 'unverified') return false
  const linkedId = pick(doc, 'event_id', 'linked_event_id')
  if (linkedId != null && String(linkedId) !== String(eventId)) return false
  if (doc?.is_reference === true || doc?.reference_only === true) return false
  return true
})
const koreanValue = value => {
  if (typeof value !== 'string') return vals(value)
  return value
    .replace(/\bup to\s+\$([\d,.]+)\s+billion\s+USD\b/gi, (_, n) => `최대 ${Number(n.replaceAll(',', '')) * 10}억 달러`)
    .replace(/\bapproximately\s+\$([\d,.]+)\s+billion\s+USD\b/gi, (_, n) => `약 ${Number(n.replaceAll(',', '')) * 10}억 달러`)
    .replace(/\b(\d{4})\s+year\b/gi, '$1년')
}
const eventCompany = x => vals(pick(x, 'companies', 'company_names', 'company', 'company_name', 'subject_name'))
const distinctDocs = docs => [...new Map(arr(docs).map(doc => [docKey(doc), doc]).filter(([key]) => key)).values()]

export default function News() {
  const [tab, setTab] = useState('events')
  const [filters, setFilters] = useState({ search: '', start: '', end: '', company: '', industry: '', event_type: '', source: '' })
  const [page, setPage] = useState(0)
  const [data, setData] = useState(null)
  const [selected, setSelected] = useState(null)
  const [detailCache, setDetailCache] = useState({})
  const [detailDocs, setDetailDocs] = useState([])
  const [summaryDocs, setSummaryDocs] = useState([])
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [sourceTab, setSourceTab] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const limit = 20

  useEffect(() => {
    let alive = true
    setLoading(true); setError(''); setData(null); setSelected(null); setDetailDocs([]); setSourceTab('all')
    const path = tab === 'events' ? '/api/news-sns/registry/events'
      : tab === 'articles' ? '/api/news-sns/articles'
        : tab === 'policy' ? '/api/news-sns/policy/releases'
          : filters.source === 'sec' ? '/api/news-sns/sec/filings' : '/api/news-sns/opendart/disclosures'
    const params = new URLSearchParams({ limit: String(limit), offset: String(page * limit) })
    if (tab === 'events') ['start', 'end', 'company', 'industry', 'event_type', 'source'].forEach(k => filters[k] && params.set(k, filters[k]))
    else if (filters.search.trim()) params.set('q', filters.search.trim())
    api(`${path}?${params}`).then(result => { if (alive) setData(result) }).catch(e => { if (alive) setError(e.message) }).finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
  }, [tab, page, filters.start, filters.end, filters.company, filters.industry, filters.event_type, filters.source])

  const rows = useMemo(() => records(data).filter(x => {
    const q = filters.search.trim().toLowerCase()
    return !q || [titleOf(x), eventCompany(x), pick(x, 'summary'), labelOf(x)].some(v => String(v || '').toLowerCase().includes(q))
  }), [data, filters.search])
  const total = Number(data?.total ?? data?.count ?? rows.length)

  useEffect(() => {
    if (tab !== 'events' || loading || error || !rows.length) { setSummaryDocs([]); setSummaryLoading(false); return }
    let alive = true
    setSummaryLoading(true)
    Promise.all(rows.map(async event => {
      const id = pick(event, 'event_id', 'id')
      if (id == null) return []
      try {
        const detail = detailCache[id] || await api(`/api/news-sns/registry/events/${encodeURIComponent(id)}`)
        if (!detailCache[id] && alive) setDetailCache(cache => ({ ...cache, [id]: detail }))
        const linkedEvent = detail.event || event
        return directDocuments(detail.documents, id).map(doc => ({ ...doc, __event: linkedEvent }))
      } catch { return [] }
    })).then(all => { if (alive) setSummaryDocs(all.flat()) }).finally(() => { if (alive) setSummaryLoading(false) })
    return () => { alive = false }
  }, [tab, loading, error, rows, detailCache])

  const openEvent = async event => {
    const id = pick(event, 'event_id', 'id')
    if (id == null) { setSelected(event); setDetailDocs(directDocuments(event.documents, id)); return }
    setSelected({ ...event, detailLoading: true }); setDetailDocs([]); setSourceTab('all')
    try {
      const detail = detailCache[id] || await api(`/api/news-sns/registry/events/${encodeURIComponent(id)}`)
      setDetailCache(cache => ({ ...cache, [id]: detail }))
      const merged = { ...(detail.event || event), core_analysis: detail.core_analysis || detail.event?.core_analysis || event.core_analysis }
      setSelected(merged)
      setDetailDocs(directDocuments(detail.documents, id))
    } catch (e) { setSelected({ ...event, detailError: e.message }); setDetailDocs([]) }
  }

  const core = selected?.core_analysis || {}
  const importance = core.importance || {}
  const novelty = core.novelty || {}
  const selectedDocs = distinctDocs(detailDocs)
  const visibleDocs = sourceTab === 'all' ? selectedDocs : selectedDocs.filter(doc => docKind(doc) === sourceTab)
  const pageDocs = distinctDocs(summaryDocs)
  const docCounts = { news: pageDocs.filter(d => docKind(d) === 'news').length, filing: pageDocs.filter(d => docKind(d) === 'filing').length, policy: pageDocs.filter(d => docKind(d) === 'policy').length }
  const options = keys => [...new Set(rows.flatMap(x => { const value = pick(x, ...keys); return Array.isArray(value) ? value.map(vals) : [vals(value)] }).filter(v => v && v !== '[object Object]'))]
  const field = (label, value) => value !== undefined && value !== null && value !== '' && <div className="rounded-lg bg-slate-50 p-3"><div className="text-[11px] text-slate-500 mb-1">{label}</div><div className="text-sm text-slate-800 whitespace-pre-wrap break-words">{String(vals(value))}</div></div>

  return <div className="space-y-4">
    <div><h1 className="text-lg font-bold text-slate-900">뉴스 · 산업 동향</h1><p className="text-xs text-slate-500">Finance API에 등록된 실제 사건, 뉴스, 공시와 정책 자료</p></div>
    <div className="flex gap-2 border-b border-slate-200">{tabs.map(([id, label]) => <button key={id} onClick={() => { setTab(id); setPage(0) }} className={`px-3 py-2 text-sm border-b-2 ${tab === id ? 'border-brand-600 text-brand-700 font-semibold' : 'border-transparent text-slate-500'}`}>{label}</button>)}</div>

    {tab === 'events' && <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
      {[["통합 사건 수", loading ? '—' : total, '현재 검색·필터 결과'], ['연결 뉴스 수', summaryLoading ? '…' : docCounts.news, '현재 페이지 사건 기준'], ['연결 공시 수', summaryLoading ? '…' : docCounts.filing, '현재 페이지 사건 기준'], ['연결 정책 수', summaryLoading ? '…' : docCounts.policy, '현재 페이지 사건 기준']].map(([label, value, note]) => <Card key={label} className="p-4"><div className="text-xs text-slate-500">{label}</div><div className="mt-1 text-2xl font-bold text-slate-900">{value}</div><div className="mt-1 text-[11px] text-slate-400">{note}</div></Card>)}
    </div>}

    <Card className="p-3 flex flex-wrap gap-2 items-center">
      <input value={filters.search} onChange={e => { setFilters({ ...filters, search: e.target.value }); setPage(0) }} placeholder="검색" className="text-sm border border-slate-300 rounded-lg px-3 py-1.5" />
      {tab === 'events' ? <>
        <input type="date" aria-label="시작일" value={filters.start} onChange={e => { setFilters({ ...filters, start: e.target.value }); setPage(0) }} className="text-sm border border-slate-300 rounded-lg px-2 py-1.5" />
        <input type="date" aria-label="종료일" value={filters.end} onChange={e => { setFilters({ ...filters, end: e.target.value }); setPage(0) }} className="text-sm border border-slate-300 rounded-lg px-2 py-1.5" />
        {[["company", "기업", ['companies', 'company_names', 'company', 'company_name']], ["industry", "산업", ['industry', 'industries']], ["event_type", "사건 유형", ['event_type', 'type', 'category']], ["source", "출처", ['source', 'source_name']]].map(([key, label, fields]) => <select key={key} aria-label={label} value={filters[key]} onChange={e => { setFilters({ ...filters, [key]: e.target.value }); setPage(0) }} className="text-sm border border-slate-300 rounded-lg px-2 py-1.5"><option value="">전체 {label}</option>{options(fields).map(value => <option key={value} value={value}>{value}</option>)}</select>)}
      </> : null}
      {tab === 'filings' && <div className="flex gap-1 ml-auto"><button onClick={() => { setFilters({ ...filters, source: 'opendart' }); setPage(0) }} className={`text-xs px-2 py-1 rounded ${filters.source !== 'sec' ? 'bg-brand-50 text-brand-700' : 'bg-slate-100 text-slate-600'}`}>OpenDART</button><button onClick={() => { setFilters({ ...filters, source: 'sec' }); setPage(0) }} className={`text-xs px-2 py-1 rounded ${filters.source === 'sec' ? 'bg-brand-50 text-brand-700' : 'bg-slate-100 text-slate-600'}`}>SEC</button></div>}
    </Card>

    <ErrorBox error={error} />
    {loading ? <Loading /> : error ? null : rows.length === 0 ? <Card><EmptyState title="조건에 맞는 자료가 없습니다" /></Card> : tab === 'events' ? <div className="grid lg:grid-cols-[2fr_3fr] gap-3 items-start">
      <div className="space-y-2">{rows.map((x, i) => {
        const id = pick(x, 'event_id', 'id')
        const eventDocs = directDocuments(detailCache[id]?.documents || x.documents, id)
        const linked = distinctDocs(eventDocs)
        const counts = { news: linked.filter(d => docKind(d) === 'news').length, filing: linked.filter(d => docKind(d) === 'filing').length, policy: linked.filter(d => docKind(d) === 'policy').length }
        const active = selected && String(pick(selected, 'event_id', 'id')) === String(id)
        return <Card key={id ?? i} className={`p-4 cursor-pointer hover:border-brand-300 ${active ? 'border-brand-400 bg-brand-50/50' : ''}`} onClick={() => openEvent(x)}>
          <div className="flex flex-wrap items-center gap-2 mb-2"><Badge tone="blue">{labelOf(x) || '사건'}</Badge><span className="text-[11px] text-slate-400 ml-auto">{fmtDate(dateOf(x))}</span></div>
          <div className="font-semibold text-sm text-slate-900">{titleOf(x)}</div>
          <div className="mt-2 flex flex-wrap gap-x-3 text-xs text-slate-500"><span>{eventCompany(x) || '관련 기업 미기재'}</span>{pick(x, 'industry', 'industries') && <span>{vals(pick(x, 'industry', 'industries'))}</span>}</div>
          <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-500"><span>중요도 {x.importance ?? x.core_analysis?.importance?.grade ?? '미분석'}</span><span>뉴스 {counts.news}</span><span>공시 {counts.filing}</span><span>정책 {counts.policy}</span></div>
        </Card>
      })}</div>
      <Card className="p-4 lg:sticky lg:top-4 max-h-[calc(100vh-7rem)] overflow-y-auto">{!selected ? <EmptyState title="사건을 선택하세요" /> : selected.detailLoading ? <Loading /> : <div className="space-y-4">
        {selected.detailError && <ErrorBox error={selected.detailError} />}
        <section><div className="flex flex-wrap gap-2 mb-2"><Badge tone="blue">{labelOf(selected) || '통합 사건'}</Badge><span className="text-xs text-slate-500">{fmtDate(dateOf(selected))}</span></div><h2 className="font-bold text-slate-900">{titleOf(selected)}</h2><div className="mt-2 flex flex-wrap gap-x-4 text-xs text-slate-500"><span>관련 기업: {eventCompany(selected) || '미기재'}</span><span>산업: {vals(pick(selected, 'industry', 'industries')) || '미기재'}</span></div></section>
        <section><h3 className="mb-2 text-sm font-semibold text-slate-800">핵심 분석 지표</h3><div className="grid grid-cols-3 gap-2">{[['중요도', importance.status === 'unavailable' ? '미분석' : vals(importance.grade) || '미분석'], ['신규성', novelty.status === 'unverified' ? '미검증' : vals(novelty.new_facts) || '미검증'], ['언급량', selectedDocs.length]].map(([label, value]) => <div key={label} className="rounded-lg border border-slate-200 bg-slate-50 p-3"><div className="text-[11px] text-slate-500">{label}</div><div className="mt-1 text-sm font-semibold text-slate-800">{value}</div></div>)}</div></section>
        {pick(selected, 'summary', 'event_summary', 'description') && <section><h3 className="mb-2 text-sm font-semibold text-slate-800">사건 요약</h3>{field('', pick(selected, 'summary', 'event_summary', 'description'))}</section>}
        <section><div className="flex items-center justify-between mb-2"><h3 className="text-sm font-semibold text-slate-800">이 사건을 구성하는 원천 자료</h3><span className="text-[11px] text-slate-400">Registry 직접 연결</span></div>
          <div className="flex flex-wrap gap-1 mb-3">{[['all', '전체'], ['news', '뉴스'], ['filing', '공시'], ['policy', '정책']].map(([key, label]) => { const n = key === 'all' ? selectedDocs.length : selectedDocs.filter(d => docKind(d) === key).length; return <button key={key} onClick={() => setSourceTab(key)} className={`rounded px-2 py-1 text-xs ${sourceTab === key ? 'bg-brand-50 text-brand-700 font-semibold' : 'bg-slate-100 text-slate-600'}`}>{label} {n}건</button> })}</div>
          {selected.detailError ? <div className="text-xs text-rose-600">원천 자료를 불러오지 못했습니다.</div> : visibleDocs.length ? <div className="space-y-2">{visibleDocs.map((doc, i) => <div key={docKey(doc) || i} className="rounded-lg border border-slate-200 p-3"><div className="flex items-center gap-2"><Badge tone="blue">{{ news: '뉴스', filing: '공시', policy: '정책', other: '자료' }[docKind(doc)]}</Badge><span className="text-[11px] text-slate-500">{pick(doc, 'source_name', 'source', 'provider') || '출처 미기재'}</span><span className="ml-auto text-[11px] text-slate-400">{fmtDate(dateOf(doc))}</span></div><div className="mt-1 text-sm font-medium text-slate-800">{titleOf(doc)}</div>{sourceUrl(doc) && <a href={sourceUrl(doc)} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-xs text-brand-600 hover:underline">원문 보기 ↗</a>}</div>)}</div> : <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">이 유형에 연결된 원천 자료가 없습니다.</div>}
        </section>
        {pick(selected, 'summary', 'event_summary', 'description') == null && field('사건 요약', null)}
        <section><h3 className="mb-2 text-sm font-semibold text-slate-800">핵심 사실 및 수치</h3>{(() => { const facts = arr(core.key_facts || importance.key_facts || selected.key_facts || selected.facts); const numeric = facts.filter(f => /\d/.test(String(pick(f, 'source_value', 'value', 'text') || vals(f)))); const rest = facts.filter(f => !numeric.includes(f)); return facts.length ? <><div className="grid sm:grid-cols-2 gap-2">{numeric.map((fact, i) => <div key={i} className="rounded-lg border border-slate-200 p-3"><div className="text-[11px] text-slate-500">{pick(fact, 'field', 'label') || '주요 수치·일정'}</div><div className="mt-1 text-sm text-slate-800">{koreanValue(pick(fact, 'source_value', 'value', 'text') || vals(fact))}{fact.unit ? ` ${fact.unit}` : ''}</div>{fact.evidence_quote && <details className="mt-2 text-xs text-slate-500"><summary className="cursor-pointer">원문 근거</summary><p className="mt-1">{fact.evidence_quote}</p></details>}</div>)}</div>{rest.map((fact, i) => <div key={`f${i}`} className="mt-2 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">{koreanValue(pick(fact, 'source_value', 'value', 'text') || vals(fact))}{fact.evidence_quote && <details className="mt-2 text-xs text-slate-500"><summary className="cursor-pointer">원문 근거</summary><p className="mt-1">{fact.evidence_quote}</p></details>}</div>)}</> : <div className="text-sm text-slate-500">저장된 핵심 사실이 없습니다.</div> })()}</section>
        <section><h3 className="mb-2 text-sm font-semibold text-slate-800">AI 분석</h3><div className="grid gap-2">{importance.status === 'unavailable' ? <div className="text-sm text-slate-500">중요도: 미분석</div> : field('중요도 판단 근거', importance.reason)}{novelty.status === 'unverified' ? <div className="text-sm text-slate-500">신규성: 미검증</div> : field('신규성 판단 근거', novelty.reason)}{core.status === 'unavailable' && <div className="text-sm text-slate-500">분석 상태: 미분석</div>}{core.status === 'unverified' && <div className="text-sm text-slate-500">분석 상태: 미검증</div>}</div></section>
      </div>}</Card>
    </div> : <div className="space-y-2">{rows.map((x, i) => <Card key={pick(x, 'id', 'article_id', 'document_id', 'filing_id', 'release_id') ?? i} className="p-4"><div className="flex items-start gap-3"><div className="flex-1"><div className="flex gap-2 items-center mb-1"><Badge tone="blue">{tab === 'filings' ? (filters.source === 'sec' ? 'SEC' : 'OpenDART') : labelOf(x) || (tab === 'policy' ? '정책' : '뉴스')}</Badge><span className="text-[11px] text-slate-400">{fmtDate(dateOf(x))}</span></div><div className="font-semibold text-sm text-slate-900">{titleOf(x)}</div><p className="text-xs text-slate-500 mt-1">{pick(x, 'summary', 'description', 'remark', 'company_name', 'source')}</p></div>{sourceUrl(x) && <a href={sourceUrl(x)} target="_blank" rel="noopener noreferrer" className="text-xs text-brand-600 whitespace-nowrap">원문 ↗</a>}</div></Card>)}</div>}

    {!loading && !error && total > limit && <div className="flex justify-center items-center gap-3 text-sm"><button disabled={page === 0} onClick={() => setPage(page - 1)} className="px-3 py-1 rounded border disabled:opacity-40">이전</button><span>{page + 1} / {Math.ceil(total / limit)}</span><button disabled={(page + 1) * limit >= total} onClick={() => setPage(page + 1)} className="px-3 py-1 rounded border disabled:opacity-40">다음</button></div>}
  </div>
}

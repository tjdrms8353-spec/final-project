import React, { useState } from 'react'
import MarketDashboardPage from './MarketDashboardPage'
import CompanyExternalAnalysis from './CompanyExternalAnalysis'

export default function Finance() {
  const [market, setMarket] = useState('SP500')
  const [range, setRange] = useState(null)
  const [view, setView] = useState('overview')
  const tabs = [['overview', '기업 외부환경 종합'], ['fx', '외환'], ['materials', '원자재'], ['rates', '금리·금융'], ['economy', '경제·산업'], ['trade', '수출입·공급망'], ['markets', '시장 지표 탐색']]
  return <div>
    <nav className="flex flex-wrap gap-2 border-b border-slate-200 bg-white px-4 py-3 sm:px-6" aria-label="금융 분석 화면">
      {tabs.map(([key, label]) => <button key={key} type="button" aria-pressed={view === key} onClick={() => setView(key)} className={`rounded-lg px-3 py-2 text-sm font-semibold ${view === key ? 'bg-blue-50 text-blue-700' : 'text-slate-600 hover:bg-slate-50'}`}>{label}</button>)}
    </nav>
    {view === 'markets' ? <MarketDashboardPage market={market} onMarket={setMarket} range={range} onRange={setRange}/> : <CompanyExternalAnalysis activeTab={view}/>}
  </div>
}

import { useEffect, useState } from 'react'
import { api, currency } from '../api'
import MetricCards from '../components/MetricCards'
import ReportFilters from '../components/ReportFilters'

const emptyFilters = { platform_id: '', category_id: '', start_date: '', end_date: '' }

export default function Analytics() {
  const [filters, setFilters] = useState(emptyFilters)
  const [applied, setApplied] = useState(emptyFilters)
  const [categories, setCategories] = useState([])
  const [platforms, setPlatforms] = useState([])
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const query = new URLSearchParams(Object.entries(applied).filter(([, value]) => value !== ''))
    Promise.all([api(`/reports/profit?${query}`, { signal: controller.signal }), api('/categories', { signal: controller.signal }), api('/platforms', { signal: controller.signal })])
      .then(([nextReport, nextCategories, nextPlatforms]) => { setReport(nextReport); setCategories(nextCategories); setPlatforms(nextPlatforms) })
      .catch((failure) => { if (failure.name !== 'AbortError') setError(failure.message) })
      .finally(() => { if (!controller.signal.aborted) setBusy(false) })
    return () => controller.abort()
  }, [applied, version])
  function apply(next = filters) {
    setBusy(true)
    setError('')
    setReport(null)
    setApplied({ ...next })
    setVersion(version + 1)
  }
  function reset() {
    setFilters(emptyFilters)
    apply(emptyFilters)
  }
  return (
    <>
      <header className="page-header"><div><p className="eyebrow">FROM SALES TO INSIGHT</p><h1>Analytics</h1><p className="muted">Find the story behind your profit.</p></div></header>
      {error && <p className="notice error" role="alert">{error}</p>}
      <ReportFilters values={filters} categories={categories} platforms={platforms} busy={busy} onChange={setFilters} onApply={() => apply()} onReset={reset} />
      {busy && <p className="empty" role="status">Generating your report…</p>}
      {report && <>
        <MetricCards metrics={[
          ['Revenue', currency(report.totals.revenue)], ['Marketplace fees', currency(report.totals.platform_fees)],
          ['Purchase costs', currency(report.totals.purchase_costs)], ['Shipping costs', currency(report.totals.shipping_costs)],
          ['Net profit', currency(report.totals.net_profit)], ['Profit margin', `${report.totals.profit_margin}%`],
        ]} />
        <section className="panel"><div className="panel-heading"><div><h2>Profitability report</h2><p className="muted">{report.totals.sold_items} sales · Sale dates are inclusive. Fees use each sale’s saved percentage.</p></div></div>
          {!report.sales.length ? <p className="empty">No sales match these filters. Try another date range or reset the filters.</p> : <div className="table-scroll"><table><caption className="sr-only">Filtered sale profitability</caption>
            <thead><tr>{['Item', 'Category', 'Platform', 'Sale date', 'Revenue', 'Fees', 'Purchase cost', 'Shipping', 'Net profit', 'Margin'].map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>{report.sales.map((sale) => <tr key={sale.id}><td>{sale.item_name}</td><td>{sale.category_name}</td><td>{sale.platform_name}</td><td>{sale.sale_date}</td><td>{currency(sale.sale_price)}</td><td>{currency(sale.platform_fee)}</td><td>{currency(sale.purchase_price)}</td><td>{currency(sale.shipping_cost)}</td><td>{currency(sale.net_profit)}</td><td>{sale.profit_margin}%</td></tr>)}</tbody>
          </table></div>}
        </section>
        <p className="muted">Profit margin is total net profit divided by revenue. Unsold purchases are excluded. A zero-revenue margin is shown as 0.00%.</p>
      </>}
    </>
  )
}

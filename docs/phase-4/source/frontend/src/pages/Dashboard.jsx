import { useEffect, useState } from 'react'
import { api, currency } from '../api'
import MetricCards from '../components/MetricCards'

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    api('/reports/summary', { signal: controller.signal }).then(setData).catch((failure) => {
      if (failure.name !== 'AbortError') setError(failure.message)
    })
    return () => controller.abort()
  }, [version])
  function refresh() {
    setData(null)
    setError('')
    setVersion(version + 1)
  }
  return (
    <>
      <header className="page-header"><div><p className="eyebrow">THE BIG PICTURE</p><h1>Dashboard</h1><p className="muted">Know what you own. See what you earn.</p></div><button onClick={refresh}>Refresh dashboard</button></header>
      {error && <p className="notice error" role="alert">{error}</p>}
      {!data && !error && <p className="empty" role="status">Loading your dashboard…</p>}
      {data && <>
        <MetricCards metrics={[
          ['Total revenue', currency(data.revenue)], ['Net realized profit', currency(data.net_profit)],
          ['Unsold inventory value', currency(data.unsold_inventory_value)], ['Items sold', data.sold_items],
        ]} />
        <p className="summary-line">{data.total_items} total items · {data.unsold_items} unsold · {currency(data.platform_fees)} marketplace fees · {data.average_profit_margin}% average sale margin</p>
        <section className="panel"><div className="panel-heading"><h2>Recent sales</h2><a href="#inventory">Manage inventory &amp; sales →</a></div>
          {!data.recent_sales.length ? <p className="empty">No completed sales yet. Your unsold inventory is tracked separately.</p> : <div className="table-scroll"><table><caption className="sr-only">Five most recent sales</caption><thead><tr><th scope="col">Item</th><th scope="col">Platform</th><th scope="col">Sale date</th><th scope="col">Revenue</th><th scope="col">Net profit</th></tr></thead><tbody>{data.recent_sales.map((sale) => <tr key={sale.id}><td>{sale.item_name}</td><td>{sale.platform_name}</td><td>{sale.sale_date}</td><td>{currency(sale.sale_price)}</td><td>{currency(sale.net_profit)}</td></tr>)}</tbody></table></div>}
        </section>
        <div className="breakdowns">{[['Profit by platform', data.by_platform], ['Profit by category', data.by_category]].map(([title, rows]) => <section className="panel" key={title}><div className="panel-heading"><h2>{title}</h2></div>{rows.length ? <ul className="performance">{rows.map((row) => <li key={row.id}><span>{row.name}<small>{row.sold_items} sold</small></span><strong>{currency(row.net_profit)}</strong></li>)}</ul> : <p className="empty">No sales to summarize yet.</p>}</section>)}</div>
      </>}
    </>
  )
}

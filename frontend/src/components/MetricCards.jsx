export default function MetricCards({ metrics }) {
  return <div className="metrics">{metrics.map(([label, value]) => <div className="panel metric" key={label}><p>{label}</p><strong>{value}</strong></div>)}</div>
}

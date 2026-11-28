import { ArrowDownRight, ArrowUpRight } from 'lucide-react'

export default function MetricCard({ label, value, note, icon: Icon, tone = 'blue' }) {
  return (
    <div className="metric-card">
      <div className="metric-card-top"><span>{label}</span><span className={`metric-icon metric-${tone}`}><Icon size={15} /></span></div>
      <div className="metric-value">{value}</div>
      <div className="metric-note">{note?.startsWith('+') ? <ArrowUpRight size={13} className="note-positive" /> : note?.startsWith('−') ? <ArrowDownRight size={13} /> : null}{note}</div>
    </div>
  )
}

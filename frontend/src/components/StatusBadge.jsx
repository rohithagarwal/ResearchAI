import { Check, LoaderCircle, CircleDot } from 'lucide-react'

export default function StatusBadge({ status = 'Researching' }) {
  const complete = status.toLowerCase() === 'completed'
  return (
    <span className={`status-badge ${complete ? 'status-complete' : 'status-active'}`}>
      {complete ? <Check size={12} /> : <LoaderCircle size={12} className="animate-spin-slow" />}
      {status}
    </span>
  )
}

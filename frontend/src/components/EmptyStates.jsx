import { AlertTriangle, ArrowRight, ClipboardList, RefreshCw, SearchX, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'

export function LoadingState() {
  return <div className="state-panel"><div className="state-shimmer-icon"><Sparkles size={19} /></div><p className="eyebrow">RESEARCHAI IS WORKING</p><h2>Building your research workspace</h2><p className="state-description">Organizing the plan, sources, and evidence as the agent works through its first pass.</p><div className="skeleton-lines"><i /><i /><i /><i /></div></div>
}

export function EmptyState() {
  return <div className="state-panel"><div className="state-icon"><SearchX size={20} /></div><p className="eyebrow">NO ACTIVE RESEARCH</p><h2>Your next question starts here</h2><p className="state-description">There isn’t a live research run in this workspace yet. Start with a question and ResearchAI will build a source-backed report.</p><Link to="/" className="primary-button">Start new research <ArrowRight size={15} /></Link></div>
}

export function ErrorState({ onRetry }) {
  return <div className="state-panel state-error"><div className="state-icon"><AlertTriangle size={20} /></div><p className="eyebrow">TEMPORARY INTERRUPTION</p><h2>We couldn’t refresh this research</h2><p className="state-description">Your question and previous findings are still here. Try again to resume the research workspace.</p><button className="secondary-button" onClick={onRetry}><RefreshCw size={14} /> Try again</button></div>
}

export function NotFoundState() {
  return <div className="state-panel"><div className="state-icon"><ClipboardList size={20} /></div><p className="eyebrow">REPORT NOT FOUND</p><h2>This report may have moved</h2><p className="state-description">Choose a report from your history or start a new research question.</p><Link to="/" className="primary-button">Back to workspace <ArrowRight size={15} /></Link></div>
}


import { Check, Circle, LoaderCircle } from 'lucide-react'

const researchStages = [
  {
    label: 'Research planning',
    detail: 'The research agent creates a plan and search queries.',
  },
  {
    label: 'Tool selection',
    detail: 'The agent selects the tools needed for the research.',
  },
  {
    label: 'Evidence gathering',
    detail: 'Search results and relevant webpages are collected.',
  },
  {
    label: 'Evidence evaluation',
    detail: 'The agent evaluates findings and checks whether more research is needed.',
  },
  {
    label: 'Report generation',
    detail: 'The final research report is generated from the collected evidence.',
  },
]

export default function StageTimeline({
  completed = false,
  compact = false,
}) {
  return (
    <div className={`stage-timeline ${compact ? 'timeline-compact' : ''}`}>
      {researchStages.map((stage, index) => {
        const done = completed
        const active = !completed && index === 0

        return (
          <div
            className={`stage-row ${done ? 'stage-done' : ''} ${active ? 'stage-current' : ''}`}
            key={stage.label}
          >
            <div className="stage-marker">
              {done ? (
                <span className="stage-check">
                  <Check size={11} />
                </span>
              ) : active ? (
                <span className="stage-spinner">
                  <LoaderCircle size={14} />
                </span>
              ) : (
                <Circle size={14} />
              )}
            </div>

            <div className="stage-copy">
              <div className="stage-label-row">
                <span className="stage-label">{stage.label}</span>

                {active && (
                  <span className="stage-now">PROCESSING</span>
                )}
              </div>

              <p>{stage.detail}</p>
            </div>
          </div>
        )
      })}
    </div>
  )
}

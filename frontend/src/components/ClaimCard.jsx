
import { ArrowUpRight, Check, CircleHelp, Minus, X } from 'lucide-react'

const verdictConfig = {
  Verified: {
    icon: Check,
    className: 'verdict-verified',
  },
  'Partially verified': {
    icon: CircleHelp,
    className: 'verdict-partial',
  },
  Contradicted: {
    icon: X,
    className: 'verdict-contradicted',
  },
  Unverified: {
    icon: Minus,
    className: 'verdict-unverified',
  },
}

export default function ClaimCard({ claim, compact = false }) {
  const config = verdictConfig[claim.verdict] || verdictConfig.Unverified
  const VerdictIcon = config.icon

  const sources = claim.relevantSources || []

  return (
    <article className={`claim-card ${compact ? 'claim-card-compact' : ''}`}>
      <div className="claim-card-head">
        <span className="claim-label">CLAIM</span>

        <span className={`verdict-pill ${config.className}`}>
          <VerdictIcon size={13} />
          {claim.verdict}
        </span>
      </div>

      <h3>{claim.claim}</h3>

      {claim.confidence !== null && claim.confidence !== undefined && (
        <div className="confidence-line">
          <span>Confidence</span>
          <strong>{claim.confidence}%</strong>
          <div className="confidence-track">
            <i style={{ width: `${claim.confidence}%` }} />
          </div>
        </div>
      )}

      {!compact && (
        <>
          <p className="claim-explanation">
            {claim.explanation}
          </p>

          {claim.evidenceSummary && (
            <p className="claim-explanation">
              <strong>Evidence summary:</strong> {claim.evidenceSummary}
            </p>
          )}

          {claim.limitations && (
            <p className="claim-explanation">
              <strong>Limitations:</strong> {claim.limitations}
            </p>
          )}
        </>
      )}

      <div className="claim-sources">
        <span>Relevant sources</span>

        {sources.length > 0 ? (
          sources.map((source) => (
            source.url ? (
              <a
                key={source.id}
                href={source.url}
                target="_blank"
                rel="noreferrer"
                title={source.title}
              >
                {source.domain}
                <ArrowUpRight size={11} />
              </a>
            ) : null
          ))
        ) : (
          <span>No relevant sources identified</span>
        )}
      </div>
    </article>
  )
}

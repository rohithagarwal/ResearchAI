
import {
  ArrowUpRight,
  BookOpen,
  FileText,
  Globe2,
  Quote,
  ShieldCheck,
} from 'lucide-react'

export default function SourceCard({ source, compact = false, index }) {
  const Icon = source.type?.includes('Peer')
    ? BookOpen
    : source.type?.includes('report')
      ? FileText
      : Globe2

  return (
    <article
      className={`source-card ${compact ? 'source-card-compact' : ''}`}
      id={source.id}
    >
      <div className="source-topline">
        <div className="source-domain-icon">
          <Icon size={15} />
        </div>

        <div className="source-site">
          <strong>{source.domain || 'Unknown source'}</strong>
          <span>{source.type || 'Web source'}</span>
        </div>

        {source.relevance !== null &&
          source.relevance !== undefined && (
            <div className="source-relevance">
              <ShieldCheck size={13} />
              <span>{source.relevance}% relevance score</span>
            </div>
          )}
      </div>

      <h3>
        {index && <span className="source-index">{index}.</span>}
        {' '}
        {source.title}
      </h3>

      <p className="source-summary">
        {source.summary || 'No summary available.'}
      </p>

      {!compact && source.snippets?.length > 0 && (
        <div className="evidence-snippets">
          {source.snippets.map((snippet, i) => (
            <div className="evidence-snippet" key={i}>
              <Quote size={13} />
              <p>{snippet}</p>
            </div>
          ))}
        </div>
      )}

      <div className="source-footer">
        <span>
          {source.published || 'Publication date not provided'}
        </span>

        {source.url && (
          <a
            href={source.url}
            target="_blank"
            rel="noreferrer"
          >
            View source <ArrowUpRight size={12} />
          </a>
        )}
      </div>
    </article>
  )
}

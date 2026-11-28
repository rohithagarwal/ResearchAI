
import { useEffect, useMemo, useState } from 'react'
import {
  ArrowDownWideNarrow,
  Download,
  Filter,
  Search,
  SlidersHorizontal,
} from 'lucide-react'

import AppShell from '../components/AppShell'
import ResearchHeader from '../components/ResearchHeader'
import SectionTitle from '../components/SectionTitle'
import SourceCard from '../components/SourceCard'

import {
  getResearch,
  createSourcesDownload,
} from '../services/researchService'

function normalizeSource(source, index) {
  const url = source.url || ''
  let domain = 'Unknown source'

  try {
    if (url) domain = new URL(url).hostname.replace(/^www\./, '')
  } catch {
    // Keep the fallback domain
  }

  const content =
    source.content ||
    source.raw_content ||
    source.summary ||
    ''

  const rawScore = source.score ?? source.relevance
  const score = Number(rawScore)

  let relevance = null

  if (rawScore !== undefined && rawScore !== null && Number.isFinite(score)) {
    relevance = Math.round(
      score <= 1 ? score * 100 : score
    )
  }

  return {
    id: `${index}-${url || source.title || 'source'}`,
    title: source.title || domain || `Source ${index + 1}`,
    domain,
    url,
    type: 'Web source',
    relevance,
    summary: content
      ? content.slice(0, 400)
      : 'No extracted content available for this source.',
    snippets: content ? [content.slice(0, 300)] : [],
    published:
      source.published_date ||
      source.published_at ||
      source.published ||
      'Date not provided',
    content,
  }
}

function FindingsContent() {
  const { pathname } = window.location
  const researchId = pathname.split('/')[2]

  const [research, setResearch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [type, setType] = useState('All sources')

  useEffect(() => {
    let active = true

    async function loadFindings() {
      try {
        setLoading(true)
        setError('')

        const result = await getResearch(researchId)

        if (active) setResearch(result)
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load findings.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    loadFindings()

    return () => {
      active = false
    }
  }, [researchId])

  const sources = useMemo(
    () =>
      (research?.findings || []).map(normalizeSource),
    [research]
  )

  const types = [
    'All sources',
    ...new Set(sources.map((source) => source.type)),
  ]

  const filtered = useMemo(() => {
    return sources.filter((source) => {
      const matchesType =
        type === 'All sources' || source.type === type

      const searchableText =
        `${source.title} ${source.domain} ${source.summary}`.toLowerCase()

      return matchesType && searchableText.includes(query.toLowerCase())
    })
  }, [sources, query, type])

  const pagesRead = sources.filter(
    (source) => source.content.trim().length > 0
  ).length

  const exportSources = () => {
    const url = createSourcesDownload(
      sources.map((source) => ({
        title: source.title,
        url: source.url,
        content: source.content,
      }))
    )

    const link = document.createElement('a')
    link.href = url
    link.download = 'researchai-sources.csv'
    link.click()

    URL.revokeObjectURL(url)
  }

  if (loading) {
    return (
      <>
        <ResearchHeader activeTab="findings" />
        <div className="empty-filter">
          <span>Loading research findings...</span>
        </div>
      </>
    )
  }

  if (error) {
    return (
      <>
        <ResearchHeader activeTab="findings" />
        <div className="empty-filter">
          <strong>Unable to load findings</strong>
          <span>{error}</span>
        </div>
      </>
    )
  }

  return (
    <>
      <ResearchHeader activeTab="findings" />

      <div className="findings-intro">
        <SectionTitle
          title="Research findings"
          description="Sources gathered and processed by your research agent."
        />

        <button
          className="secondary-button"
          onClick={exportSources}
          disabled={!sources.length}
        >
          <Download size={14} />
          Export sources
        </button>
      </div>

      <div className="finding-summary-strip">
        <div>
          <span className="finding-summary-number">
            {sources.length}
          </span>
          <span>sources discovered</span>
        </div>

        <span className="summary-divider" />

        <div>
          <span className="finding-summary-number">
            {pagesRead}
          </span>
          <span>sources with extracted content</span>
        </div>

        <span className="summary-divider" />

        <div>
          <span className="finding-quality-dot" />
          <span>Relevance assessed where available</span>
        </div>
      </div>

      <div className="filter-row">
        <label className="finding-search">
          <Search size={15} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search findings..."
          />
        </label>

        <div className="filter-control">
          <Filter size={14} />

          <select
            value={type}
            onChange={(event) => setType(event.target.value)}
            aria-label="Filter source type"
          >
            {types.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </div>

        <div className="filter-control sort-control">
          <ArrowDownWideNarrow size={14} />
          Sources
        </div>

        <button
          className="icon-button bordered-icon"
          aria-label="More filters"
          title="No additional filters available yet"
        >
          <SlidersHorizontal size={15} />
        </button>
      </div>

      <div className="source-results-heading">
        <span>RESEARCH SOURCES</span>
        <span>{filtered.length} of {sources.length} shown</span>
      </div>

      {filtered.length ? (
        <div className="source-list">
          {filtered.map((source, index) => (
            <SourceCard
              source={source}
              index={String(index + 1).padStart(2, '0')}
              key={source.id}
            />
          ))}
        </div>
      ) : (
        <div className="empty-filter">
          <Search size={17} />
          <strong>
            {sources.length
              ? 'No findings match those filters'
              : 'No research findings available'}
          </strong>
          <span>
            {sources.length
              ? 'Try another search term.'
              : 'The backend did not return any sources.'}
          </span>
        </div>
      )}

      <div className="findings-footnote">
        Showing {filtered.length} of {sources.length} research sources.
      </div>
    </>
  )
}

export default function FindingsPage() {
  return (
    <AppShell>
      <FindingsContent />
    </AppShell>
  )
}

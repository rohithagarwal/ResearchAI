
import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Check, CircleHelp, Filter, ShieldCheck, X } from 'lucide-react'

import AppShell from '../components/AppShell'
import ResearchHeader from '../components/ResearchHeader'
import SectionTitle from '../components/SectionTitle'
import ClaimCard from '../components/ClaimCard'
import SourceCard from '../components/SourceCard'
import { getResearch } from '../services/researchService'

function normalizeVerdict(value) {
  const verdict = String(value || '').toLowerCase()

  if (verdict.includes('partial')) return 'Partially verified'
  if (verdict.includes('contradict')) return 'Contradicted'
  if (verdict.includes('verified')) return 'Verified'

  return 'Unverified'
}

function normalizeSource(source, index) {
  const url = source.url || ''
  let domain = 'Unknown source'

  try {
    if (url) domain = new URL(url).hostname.replace(/^www\./, '')
  } catch {
    // Retain fallback domain
  }

  const content = source.content || source.raw_content || ''

  return {
    id: `${index}-${url || source.title || 'source'}`,
    title: source.title || 'Untitled source',
    domain,
    url,
    type: source.source_type || 'Web source',
    relevance: null,
    summary: content.slice(0, 350) || 'No extracted content available.',
    snippets: content ? [content.slice(0, 250)] : [],
    published: source.published_date || 'Date not provided',
    content,
    sourceNumber: source.source_number,
  }
}

function normalizeClaim(item, index) {
  const confidence = Number(item.confidence)

  const relevantSources = Array.isArray(item.relevant_sources)
    ? item.relevant_sources.map(normalizeSource)
    : []

  return {
    id: `claim-${index}`,
    claim: item.claim || 'Claim text unavailable',
    verdict: normalizeVerdict(item.verdict),
    confidence: Number.isFinite(confidence)
      ? Math.max(0, Math.min(100, confidence))
      : null,
    explanation: item.explanation || 'No explanation provided.',
    evidenceSummary: item.evidence_summary || 'No evidence summary available.',
    limitations: item.limitations || '',
    relevantSources,
  }
}

function FactCheckContent() {
  const { id } = useParams()

  const [research, setResearch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('All claims')

  useEffect(() => {
    let active = true

    async function loadResearch() {
      try {
        setLoading(true)
        setError('')

        const result = await getResearch(id)

        if (active) setResearch(result)
      } catch (err) {
        if (active) {
          setError(err.message || 'Unable to load fact-check results.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    loadResearch()

    return () => {
      active = false
    }
  }, [id])

  const findings = useMemo(
    () => (research?.findings || []).map(normalizeSource),
    [research]
  )

  const claims = useMemo(
    () => (research?.factChecks || []).map(normalizeClaim),
    [research]
  )

  const filtered = useMemo(
    () => claims.filter(
      (claim) => filter === 'All claims' || claim.verdict === filter
    ),
    [claims, filter]
  )

  const count = (verdict) =>
    claims.filter((claim) => claim.verdict === verdict).length

  const relevantSources = useMemo(() => {
    const unique = new Map()

    claims.forEach((claim) => {
      claim.relevantSources.forEach((source) => {
        if (source.url) unique.set(source.url, source)
      })
    })

    return Array.from(unique.values())
  }, [claims])

  if (loading) {
    return (
      <>
        <ResearchHeader activeTab="fact-check" />
        <div className="empty-filter">Loading fact-check results...</div>
      </>
    )
  }

  if (error) {
    return (
      <>
        <ResearchHeader activeTab="fact-check" />
        <div className="empty-filter">
          <strong>Unable to load fact-check results</strong>
          <span>{error}</span>
        </div>
      </>
    )
  }

  return (
    <>
      <ResearchHeader activeTab="fact-check" />

      <div className="fact-intro">
        <SectionTitle
          title="Fact-checking"
          description="Claims assessed against available research evidence."
        />
        <span className="fact-run-tag">
          <ShieldCheck size={14} />
          {claims.length} claims reviewed
        </span>
      </div>

      <div className="verdict-summary-grid">
        <div className="verdict-summary-card">
          <span className="summary-verdict-icon verdict-verified">
            <Check size={15} />
          </span>
          <div>
            <strong>{count('Verified')}</strong>
            <span>Verified</span>
          </div>
          <small>Evidence supports claim</small>
        </div>

        <div className="verdict-summary-card">
          <span className="summary-verdict-icon verdict-partial">
            <CircleHelp size={15} />
          </span>
          <div>
            <strong>{count('Partially verified')}</strong>
            <span>Partially verified</span>
          </div>
          <small>Needs context</small>
        </div>

        <div className="verdict-summary-card">
          <span className="summary-verdict-icon verdict-contradicted">
            <X size={15} />
          </span>
          <div>
            <strong>{count('Contradicted')}</strong>
            <span>Contradicted</span>
          </div>
          <small>Evidence conflicts</small>
        </div>

        <div className="verdict-summary-card">
          <span className="summary-verdict-icon verdict-unverified">
            <CircleHelp size={15} />
          </span>
          <div>
            <strong>{count('Unverified')}</strong>
            <span>Unverified</span>
          </div>
          <small>Insufficient evidence</small>
        </div>
      </div>

      <div className="claims-toolbar">
        <div>
          <h2>Evaluated claims</h2>
          <span>Claims and their individual evidence assessments</span>
        </div>

        <label className="filter-control">
          <Filter size={14} />
          <select
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            aria-label="Filter verdicts"
          >
            {[
              'All claims',
              'Verified',
              'Partially verified',
              'Contradicted',
              'Unverified',
            ].map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
      </div>

      {filtered.length > 0 ? (
        <div className="claims-list">
          {filtered.map((claim) => (
            <ClaimCard key={claim.id} claim={claim} />
          ))}
        </div>
      ) : (
        <div className="empty-filter">
          <ShieldCheck size={20} />
          <strong>
            {claims.length
              ? 'No claims match this filter'
              : 'No fact-check results available'}
          </strong>
          <span>
            {claims.length
              ? 'Try another verdict filter.'
              : 'The research agent did not return any fact-check assessments.'}
          </span>
        </div>
      )}

      <section className="supporting-evidence">
        <div className="supporting-heading">
          <div>
            <span className="eyebrow">SOURCE CONTEXT</span>
            <h2>Relevant fact-check sources</h2>
          </div>
          <span>{relevantSources.length} sources</span>
        </div>

        {relevantSources.length > 0 ? (
          <div className="supporting-grid">
            {relevantSources.map((source) => (
              <SourceCard source={source} compact key={source.id} />
            ))}
          </div>
        ) : (
          <p>No relevant source references were returned.</p>
        )}
      </section>

      <section className="supporting-evidence">
        <div className="supporting-heading">
          <div>
            <span className="eyebrow">RESEARCH CONTEXT</span>
            <h2>Original research findings</h2>
          </div>
          <span>{findings.length} findings</span>
        </div>

        {findings.length > 0 ? (
          <div className="supporting-grid">
            {findings.map((source) => (
              <SourceCard source={source} compact key={source.id} />
            ))}
          </div>
        ) : (
          <p>No original research findings available.</p>
        )}
      </section>
    </>
  )
}

export default function FactCheckPage() {
  return (
    <AppShell>
      <FactCheckContent />
    </AppShell>
  )
}

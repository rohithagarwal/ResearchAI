import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Bookmark,
  BrainCircuit,
  Clock3,
  FileText,
  Search,
  Settings2,
  Sparkles,
  RefreshCw,
  AlertCircle,
  Database,
  Globe2,
  Layers3,
} from 'lucide-react'
import AppShell from '../components/AppShell'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

function getStoredResearch() {
  const researchItems = []

  for (let index = 0; index < sessionStorage.length; index += 1) {
    const key = sessionStorage.key(index)

    if (!key?.startsWith('research:')) continue

    try {
      const item = JSON.parse(sessionStorage.getItem(key))

      if (item?.id && item?.report) {
        researchItems.push(item)
      }
    } catch {
      // Ignore invalid session storage entries.
    }
  }

  return researchItems.sort((a, b) => {
    return (b.createdAt || 0) - (a.createdAt || 0)
  })
}

function formatDate(timestamp) {
  if (!timestamp) return 'Saved research'

  const date = new Date(timestamp)

  if (Number.isNaN(date.getTime())) return 'Saved research'

  return date.toLocaleString()
}

function MetricCard({ icon: Icon, label, value, detail }) {
  return (
    <div
      className="settings-card"
      style={{
        padding: '18px',
        minWidth: 0,
        display: 'flex',
        flexDirection: 'column',
        gap: '9px',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <Icon size={16} />
        <span style={{ fontSize: '0.85rem', opacity: 0.75 }}>{label}</span>
      </div>
      <strong style={{ fontSize: '1.65rem', lineHeight: 1.1 }}>
        {value ?? 0}
      </strong>
      <span style={{ fontSize: '0.78rem', opacity: 0.65 }}>{detail}</span>
    </div>
  )
}

export function SavedReportsPage() {
  const [reports, setReports] = useState([])
  const [search, setSearch] = useState('')

  useEffect(() => {
    setReports(getStoredResearch())
  }, [])

  const filteredReports = useMemo(() => {
    const term = search.trim().toLowerCase()

    if (!term) return reports

    return reports.filter((report) =>
      (report.title || '').toLowerCase().includes(term)
    )
  }, [reports, search])

  return (
    <AppShell>
      <div className="collection-page">
        <div className="collection-heading">
          <div className="collection-icon">
            <Bookmark size={17} />
          </div>

          <div>
            <p className="eyebrow">YOUR LIBRARY</p>
            <h1>Research reports</h1>
            <p>Reports generated from your research sessions.</p>
          </div>
        </div>

        <div className="collection-toolbar">
          <span>
            {reports.length} {reports.length === 1 ? 'report' : 'reports'}
          </span>

          <label className="secondary-button">
            <Search size={14} />
            <input
              type="search"
              placeholder="Search reports"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        </div>

        {filteredReports.length > 0 ? (
          <div className="saved-report-list">
            {filteredReports.map((report) => (
              <Link
                to={`/research/${report.id}/report`}
                className="saved-report-card"
                key={report.id}
              >
                <span className="saved-report-file">
                  <FileText size={17} />
                </span>

                <div className="saved-report-info">
                  <span className="saved-label">
                    RESEARCH REPORT · {formatDate(report.createdAt)}
                  </span>

                  <h2>{report.title || 'Untitled research'}</h2>

                  <p>
                    {report.findings?.length || 0} sources ·{' '}
                    {report.factChecks?.length || 0} fact checks
                  </p>

                  <span className="saved-meta">
                    <Clock3 size={12} />
                    {report.iteration || 0} research iterations
                  </span>
                </div>

                <ArrowRight size={15} className="saved-arrow" />
              </Link>
            ))}
          </div>
        ) : (
          <div className="empty-state">
            <FileText size={28} />
            <h2>
              {search ? 'No matching reports' : 'No research reports yet'}
            </h2>
            <p>
              {search
                ? 'Try searching with a different phrase.'
                : 'Complete a research session to see its generated report here.'}
            </p>

            {!search && (
              <Link to="/" className="primary-button">
                Start new research
              </Link>
            )}
          </div>
        )}
      </div>
    </AppShell>
  )
}

export function ResearchMemoryPage() {
  const [memory, setMemory] = useState({
    summary: {
      total_findings: 0,
      total_sessions: 0,
      pages_read: 0,
      search_snippets: 0,
    },
    sessions: [],
    findings: [],
  })
  const [search, setSearch] = useState('')
  const [selectedSession, setSelectedSession] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadMemory(searchTerm = search, sessionId = selectedSession) {
    setLoading(true)
    setError('')

    try {
      const params = new URLSearchParams()

      if (searchTerm.trim()) params.set('search', searchTerm.trim())
      if (sessionId) params.set('session_id', sessionId)
      params.set('limit', '200')

      const response = await fetch(
        `${API_BASE_URL}/api/memory?${params.toString()}`
      )

      if (!response.ok) {
        let message = `Memory API returned HTTP ${response.status}`

        try {
          const body = await response.json()
          if (body?.detail) message = body.detail
        } catch {
          // Keep the HTTP status message.
        }

        throw new Error(message)
      }

      const data = await response.json()

      if (data.status !== 'success') {
        throw new Error('The memory API returned an unexpected response.')
      }

      setMemory({
        summary: data.summary || {
          total_findings: 0,
          total_sessions: 0,
          pages_read: 0,
          search_snippets: 0,
        },
        sessions: data.sessions || [],
        findings: data.findings || [],
      })
    } catch (requestError) {
      setError(
        requestError.message ||
        'Unable to connect to the ResearchAI backend.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadMemory('', '')
    // Load once when the page mounts.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleSearch = (event) => {
    const value = event.target.value
    setSearch(value)
    loadMemory(value, selectedSession)
  }

  const handleSessionChange = (event) => {
    const value = event.target.value
    setSelectedSession(value)
    loadMemory(search, value)
  }

  const summary = memory.summary

  return (
    <AppShell>
      <div className="collection-page">
        <div className="collection-heading">
          <div className="collection-icon memory-icon">
            <BrainCircuit size={17} />
          </div>

          <div>
            <p className="eyebrow">PERSONAL CONTEXT</p>
            <h1>Research memory</h1>
            <p>Browse findings retained in your local SQLite database.</p>
          </div>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
            gap: '12px',
            margin: '22px 0',
          }}
        >
          <MetricCard
            icon={Database}
            label="Stored findings"
            value={summary.total_findings}
            detail="All saved source records"
          />
          <MetricCard
            icon={Layers3}
            label="Research sessions"
            value={summary.total_sessions}
            detail="Distinct session IDs"
          />
          <MetricCard
            icon={Globe2}
            label="Pages successfully read"
            value={summary.pages_read}
            detail="Extracted by Page Reader"
          />
          <MetricCard
            icon={Search}
            label="Search snippets"
            value={summary.search_snippets}
            detail="Content from search results"
          />
        </div>

        <div
          className="collection-toolbar"
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '12px',
            alignItems: 'center',
          }}
        >
          <label
            className="secondary-button"
            style={{ flex: '1 1 230px' }}
          >
            <Search size={14} />
            <input
              type="search"
              placeholder="Search queries, titles, URLs or content"
              value={search}
              onChange={handleSearch}
            />
          </label>

          <select
            value={selectedSession}
            onChange={handleSessionChange}
            aria-label="Filter by research session"
            style={{
              minHeight: '40px',
              maxWidth: '100%',
              padding: '8px 12px',
              borderRadius: '8px',
            }}
          >
            <option value="">All sessions</option>
            {memory.sessions.map((session) => (
              <option
                key={`${session.session_id}-${session.query}`}
                value={session.session_id}
              >
                {session.query.slice(0, 65)}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="secondary-button"
            onClick={() => loadMemory()}
            disabled={loading}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '7px',
              cursor: loading ? 'wait' : 'pointer',
            }}
          >
            <RefreshCw size={14} />
            Refresh
          </button>
        </div>

        {error && (
          <div
            role="alert"
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '10px',
              padding: '14px',
              margin: '16px 0',
              border: '1px solid rgba(220, 70, 70, 0.35)',
              borderRadius: '10px',
            }}
          >
            <AlertCircle size={17} />
            <div>
              <strong>Could not load research memory</strong>
              <p style={{ margin: '5px 0 0' }}>{error}</p>
              <p style={{ margin: '5px 0 0', opacity: 0.75 }}>
                Make sure the FastAPI backend is running on port 8000.
              </p>
            </div>
          </div>
        )}

        {loading ? (
          <div className="empty-state">
            <RefreshCw size={24} />
            <h2>Loading research memory</h2>
            <p>Retrieving saved findings from SQLite.</p>
          </div>
        ) : memory.findings.length > 0 ? (
          <div style={{ marginTop: '20px' }}>
            <div className="collection-toolbar">
              <strong>{memory.findings.length} findings shown</strong>
              <span style={{ opacity: 0.7 }}>Most recent first</span>
            </div>

            <div className="saved-report-list">
              {memory.findings.map((finding) => (
                <article
                  className="saved-report-card"
                  key={`${finding.session_id}-${finding.id}`}
                  style={{ alignItems: 'flex-start' }}
                >
                  <span className="saved-report-file">
                    <FileText size={17} />
                  </span>

                  <div
                    className="saved-report-info"
                    style={{ minWidth: 0, width: '100%' }}
                  >
                    <span className="saved-label">
                      {finding.page_read_success
                        ? 'PAGE READ SUCCESSFULLY'
                        : finding.content_source === 'search_snippet'
                          ? 'SEARCH SNIPPET'
                          : 'SAVED FINDING'}
                      {' · '}
                      {formatDate(finding.created_at)}
                    </span>

                    <h2 style={{ overflowWrap: 'anywhere' }}>
                      {finding.title || 'Untitled source'}
                    </h2>

                    <p style={{ overflowWrap: 'anywhere' }}>
                      Research query: {finding.query}
                    </p>

                    {finding.url && (
                      <p style={{ overflowWrap: 'anywhere' }}>
                        <a
                          href={finding.url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {finding.url}
                        </a>
                      </p>
                    )}

                    {finding.content && (
                      <p style={{ whiteSpace: 'pre-wrap' }}>
                        {finding.content.slice(0, 350)}
                        {finding.content.length > 350 ? '…' : ''}
                      </p>
                    )}

                    <span className="saved-meta">
                      {finding.content_type
                        ? `${finding.content_type.toUpperCase()} · `
                        : ''}
                      Session: {finding.session_id.slice(0, 8)}…
                    </span>

                    {finding.page_read_error && (
                      <p style={{ marginTop: '7px', opacity: 0.75 }}>
                        Page Reader note: {finding.page_read_error}
                      </p>
                    )}
                  </div>
                </article>
              ))}
            </div>
          </div>
        ) : (
          <div className="empty-state">
            <BrainCircuit size={28} />
            <h2>
              {error ? 'Memory is currently unavailable' : 'No saved findings found'}
            </h2>
            <p>
              {error
                ? 'Resolve the backend connection issue and refresh this page.'
                : 'Your SQLite database does not contain findings matching these filters yet.'}
            </p>
          </div>
        )}
      </div>
    </AppShell>
  )
}

export function SettingsPage() {
  return (
    <AppShell>
      <div className="collection-page settings-page">
        <div className="collection-heading">
          <div className="collection-icon">
            <Settings2 size={17} />
          </div>

          <div>
            <p className="eyebrow">PREFERENCES</p>
            <h1>Settings</h1>
            <p>ResearchAI application settings.</p>
          </div>
        </div>

        <div className="settings-card">
          <div className="settings-section">
            <div>
              <h2>Research preferences</h2>
              <p>
                Research depth and preferred source settings are not yet
                connected to the backend.
              </p>
            </div>
          </div>

          <div className="settings-section">
            <div>
              <h2>Research memory</h2>
              <p>
                Memory preferences will become configurable once the
                memory management API is implemented.
              </p>
            </div>
          </div>

          <div className="settings-section">
            <div>
              <h2>Appearance</h2>
              <p>
                Theme selection is not currently connected to persistent
                application settings.
              </p>
            </div>
          </div>
        </div>

        <div className="settings-footer">
          <span>ResearchAI</span>
          <span>Version 1.0.0</span>
        </div>
      </div>
    </AppShell>
  )
}

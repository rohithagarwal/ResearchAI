import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BookOpen,
  Check,
  Clock3,
  FileCheck2,
  FileText,
  Globe2,
  Layers3,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Target,
  Wrench,
} from 'lucide-react'

import AppShell from '../components/AppShell'
import ResearchHeader from '../components/ResearchHeader'
import SectionTitle from '../components/SectionTitle'
import MetricCard from '../components/MetricCard'
import StageTimeline from '../components/StageTimeline'
import { ErrorState, LoadingState } from '../components/EmptyStates'
import { getResearch } from '../services/researchService'

const toolIcons = {
  web_search: Search,
  search: Search,
  page_reader: FileText,
  fact_checker: ShieldCheck,
  research_memory: BookOpen,
  memory: BookOpen,
  report_generator: FileText,
}

function formatToolName(tool) {
  if (typeof tool === 'string') {
    return tool
      .replaceAll('_', ' ')
      .replace(/\b\w/g, (character) => character.toUpperCase())
  }

  return tool?.name || tool?.tool || 'Research tool'
}

function normalizePlan(plan) {
  if (Array.isArray(plan)) {
    return plan.map((step) =>
      typeof step === 'string'
        ? step
        : step?.description || step?.task || step?.title || JSON.stringify(step)
    )
  }

  if (typeof plan === 'string' && plan.trim()) {
    return plan
      .split(/\n/)
      .map((step) => step.replace(/^\s*(?:[-*]|\d+[.)])\s*/, '').trim())
      .filter(Boolean)
  }

  return []
}

function WorkspaceContent() {
  const { id } = useParams()

  const [research, setResearch] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showAllStages, setShowAllStages] = useState(false)

  async function loadResearch() {
    try {
      setLoading(true)
      setError('')

      const result = await getResearch(id)
      setResearch(result)
    } catch (err) {
      setError(err.message || 'Unable to load research.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadResearch()
  }, [id])

  if (loading) {
    return (
      <>
        <ResearchHeader activeTab="overview" />
        <LoadingState />
      </>
    )
  }

  if (error || !research) {
    return (
      <>
        <ResearchHeader activeTab="overview" />
        <ErrorState onRetry={loadResearch} />
      </>
    )
  }

  const findings = research.findings || []
  const factChecks = research.factChecks || []
  const tools = research.selectedTools || []
  const plan = normalizePlan(research.plan)

  const iteration = research.iteration || 0

  // Count only pages that the Page Reader successfully extracted.
  const pagesRead = findings.filter(
    (item) => item.page_read_success === true
  ).length

  // Search snippets are tracked separately from extracted webpages.
  const searchSnippets = findings.filter(
    (item) => item.content_source === 'search_snippet'
  ).length

  const completed =
    research.status === 'Completed' ||
    research.status === 'completed'

  const hasReport = Boolean(research.report)

  const toolList = tools.map((tool) => {
    const name = formatToolName(tool)
    const key = name.toLowerCase().replaceAll(' ', '_')
    const Icon = toolIcons[key] || Wrench

    return { name, Icon }
  })

  return (
    <>
      <ResearchHeader activeTab="overview" completed={completed} />

      {completed && (
        <div className="completion-banner">
          <div className="completion-check">
            <Check size={14} />
          </div>

          <div>
            <strong>Research execution finished</strong>
            <span>
              {iteration} research iterations · {findings.length} findings
              {hasReport ? ' · Report available' : ''}
            </span>
          </div>

          {hasReport && (
            <Link to={`/research/${id}/report`}>
              Open final report <ArrowRight size={14} />
            </Link>
          )}
        </div>
      )}

      <div className="metrics-grid">
        <MetricCard
          label="Sources discovered"
          value={findings.length}
          note="Findings returned by the research agent"
          icon={Globe2}
        />

        <MetricCard
          label="Pages successfully read"
          value={pagesRead}
          note={`${searchSnippets} search snippets available`}
          icon={BookOpen}
          tone="violet"
        />

        <MetricCard
          label="Claims fact-checked"
          value={factChecks.length}
          note="Fact-check results returned by the agent"
          icon={ShieldCheck}
          tone="green"
        />

        <MetricCard
          label="Research iterations"
          value={iteration}
          note="Iterations completed by the research graph"
          icon={RefreshCw}
          tone="amber"
        />
      </div>

      <div className="workspace-grid">
        <div className="workspace-main-column">

          <section className="panel progress-panel">
            <div className="panel-heading">
              <SectionTitle
                title="Research activity"
                description="Execution results from your autonomous research agent"
                icon={Activity}
              />

              <span className={`live-tag ${completed ? 'live-tag-done' : ''}`}>
                <i />
                {completed ? 'COMPLETE' : 'IN PROGRESS'}
              </span>
            </div>

            <div className="iteration-strip">
              <span className="iteration-icon">
                <RefreshCw size={14} />
              </span>

              <div>
                <strong>
                  {iteration} research iterations completed
                </strong>
                <span>
                  {research.evaluationReasoning ||
                    'Research evaluation information is not available.'}
                </span>
              </div>

              <button
                className="subtle-icon"
                onClick={() => setShowAllStages(!showAllStages)}
              >
                {showAllStages ? 'Less' : 'Details'}
              </button>
            </div>

            <StageTimeline
              completed={completed}
              compact={!showAllStages && !completed}
            />

            {!completed && !showAllStages && (
              <button
                className="timeline-expand"
                onClick={() => setShowAllStages(true)}
              >
                Show research stages <ArrowRight size={13} />
              </button>
            )}
          </section>

          <section className="panel plan-panel">
            <div className="panel-heading">
              <SectionTitle
                title="Research plan"
                description="Generated by the research planner"
                icon={Target}
              />

              <span className="plan-progress">
                {plan.length} research steps
              </span>
            </div>

            {plan.length > 0 ? (
              <div className="plan-list">
                {plan.map((step, index) => (
                  <div className="plan-item" key={`${index}-${step}`}>
                    <span className="plan-step-number plan-step-done">
                      <Check size={12} />
                    </span>

                    <span className="plan-completed">{step}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p>No research plan was returned by the backend.</p>
            )}

            <div className="plan-footer">
              <span>
                <Sparkles size={13} />
                Generated from your research question
              </span>
            </div>
          </section>

          {research.missingInformation && (
            <section className="panel">
              <SectionTitle
                title="Research gaps"
                description="Information identified by the evaluator"
                icon={FileCheck2}
              />

              <p>{research.missingInformation}</p>
            </section>
          )}

        </div>

        <aside className="workspace-side-column">

          <section className="panel tools-panel">
            <SectionTitle
              title="Selected tools"
              description="Tools selected by the autonomous agent"
              icon={Wrench}
            />

            {toolList.length > 0 ? (
              <div className="tool-list">
                {toolList.map(({ name, Icon }, index) => (
                  <div className="tool-row" key={`${name}-${index}`}>
                    <span className={`tool-icon tool-color-${index % 4}`}>
                      <Icon size={14} />
                    </span>

                    <span>{name}</span>
                    <span className="tool-state">Selected</span>
                  </div>
                ))}
              </div>
            ) : (
              <p>No selected tools were returned.</p>
            )}

            <div className="tools-note">
              <Layers3 size={13} />
              Tools are selected dynamically during research
            </div>
          </section>

          <section className="panel run-panel">
            <div className="run-panel-title">
              <span className="run-panel-icon">
                <Clock3 size={15} />
              </span>

              <div>
                <strong>Research run</strong>
                <span>Execution metadata</span>
              </div>
            </div>

            <div className="run-details">
              <div>
                <span>Status</span>
                <strong>{research.status}</strong>
              </div>

              <div>
                <span>Iterations</span>
                <strong>{iteration}</strong>
              </div>

              <div>
                <span>Report</span>
                <strong>{hasReport ? 'Available' : 'Unavailable'}</strong>
              </div>
            </div>

            <div className="run-note">
              <Clock3 size={13} />
              Research execution is handled by LangGraph.
            </div>
          </section>

          <section className="panel evidence-preview">
            <SectionTitle
              title="Evidence review"
              icon={FileCheck2}
            />

            <div className="evidence-stat-list">
              <div>
                <span className="evidence-stat-dot dot-solid" />
                Research findings
                <span>{findings.length}</span>
              </div>

              <div>
                <span className="evidence-stat-dot dot-outline" />
                Fact-check results
                <span>{factChecks.length}</span>
              </div>
            </div>

            <Link
              to={`/research/${id}/findings`}
              className="inline-arrow"
            >
              Review source findings <ArrowRight size={13} />
            </Link>
          </section>

        </aside>
      </div>
    </>
  )
}

export default function WorkspacePage() {
  return (
    <AppShell>
      <WorkspaceContent />
    </AppShell>
  )
}

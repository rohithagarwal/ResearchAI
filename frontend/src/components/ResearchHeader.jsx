
import { useEffect, useState } from 'react'
import { NavLink, useParams } from 'react-router-dom'
import { Clock3 } from 'lucide-react'

import StatusBadge from './StatusBadge'
import { getResearch } from '../services/researchService'

export default function ResearchHeader({ activeTab, completed = false }) {
  const { id } = useParams()

  const [research, setResearch] = useState(null)

  useEffect(() => {
    let active = true

    async function loadResearch() {
      try {
        const result = await getResearch(id)

        if (active) {
          setResearch(result)
        }
      } catch (error) {
        console.error('Unable to load research header:', error)
      }
    }

    if (id) {
      loadResearch()
    }

    return () => {
      active = false
    }
  }, [id])

  const tabs = [
    { to: '', label: 'Overview' },
    {
      to: '/findings',
      label: 'Findings',
      count: research?.findings?.length ?? 0,
    },
    {
      to: '/fact-check',
      label: 'Fact-check',
      count: research?.factChecks?.length ?? 0,
    },
    { to: '/report', label: 'Final report' },
  ]

  const isComplete =
    completed ||
    activeTab === 'report' ||
    research?.status === 'completed' ||
    research?.status === 'Completed'

  return (
    <div className="research-header">
      <div className="research-kicker">
        <span className="breadcrumb-link">Research</span>
        <span>/</span>
        <span>{research?.title || 'Research session'}</span>
      </div>

      <div className="research-title-row">
        <div className="research-title-copy">
          <h1>{research?.title || 'Loading research...'}</h1>

          <div className="research-meta">
            {research && (
              <>
                <StatusBadge
                  status={isComplete ? 'Completed' : research.status}
                />
                <span className="meta-dot">·</span>
                <Clock3 size={13} />
                <span>
                  {research.iteration} research iterations
                </span>
              </>
            )}
          </div>
        </div>
      </div>

      <nav className="research-tabs" aria-label="Research sections">
        {tabs.map((tab) => {
          const to = `/research/${id}${tab.to}`

          return (
            <NavLink
              key={tab.label}
              to={to}
              end={!tab.to}
              className={({ isActive }) =>
                `research-tab ${
                  activeTab === tab.label.toLowerCase() || isActive
                    ? 'research-tab-active'
                    : ''
                }`
              }
            >
              <span>{tab.label}</span>

              {tab.count !== undefined && (
                <span className="tab-count">{tab.count}</span>
              )}
            </NavLink>
          )
        })}
      </nav>
    </div>
  )
}

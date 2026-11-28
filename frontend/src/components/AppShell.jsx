
import { useEffect, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import {
  Archive,
  Bookmark,
  BrainCircuit,
  ChevronDown,
  ChevronsUpDown,
  CircleHelp,
  Menu,
  PanelLeftClose,
  Plus,
  Search,
  Settings2,
  Sparkles,
  X,
} from 'lucide-react'

const mainLinks = [
  { to: '/saved', label: 'Saved reports', icon: Bookmark },
  { to: '/memory', label: 'Research memory', icon: BrainCircuit },
]

function NavItem({ to, icon: Icon, children, onClick }) {
  return (
    <NavLink
      to={to}
      onClick={onClick}
      className={({ isActive }) =>
        `nav-item ${isActive ? 'nav-item-active' : ''}`
      }
    >
      <Icon size={16} strokeWidth={1.8} />
      <span>{children}</span>
    </NavLink>
  )
}

function getRecentResearch() {
  try {
    const items = []

    for (let index = 0; index < sessionStorage.length; index++) {
      const key = sessionStorage.key(index)

      if (!key?.startsWith('research:')) continue

      const raw = sessionStorage.getItem(key)
      if (!raw) continue

      const research = JSON.parse(raw)

      if (research.id && research.title) {
        items.push({
          id: research.id,
          title: research.title,
          status: research.status,
        })
      }
    }

    return items.reverse()
  } catch (error) {
    console.error('Unable to load recent research:', error)
    return []
  }
}

function Sidebar({
  collapsed,
  setCollapsed,
  mobileOpen,
  setMobileOpen,
  historyItems,
}) {
  return (
    <>
      {mobileOpen && (
        <button
          className="mobile-scrim"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={`sidebar ${collapsed ? 'sidebar-collapsed' : ''} ${
          mobileOpen ? 'sidebar-mobile-open' : ''
        }`}
      >
        <div className="brand-row">
          <Link to="/" className="brand-mark" aria-label="ResearchAI home">
            <span className="brand-symbol">
              <Sparkles size={17} strokeWidth={2} />
            </span>

            {!collapsed && (
              <span className="brand-name">
                research<span>ai</span>
              </span>
            )}
          </Link>

          <button
            className="icon-button sidebar-toggle"
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            <PanelLeftClose size={16} />
          </button>

          <button
            className="icon-button mobile-close"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">R</div>

          {!collapsed && (
            <>
              <div className="workspace-copy">
                <strong>ResearchAI</strong>
                <span>Personal workspace</span>
              </div>

              <ChevronsUpDown size={14} className="text-muted" />
            </>
          )}
        </div>

        <div className="sidebar-scroll">
          <div className="sidebar-section">
            {!collapsed && (
              <div className="sidebar-label">Workspace</div>
            )}

            <Link
              to="/"
              className="new-research-button"
              onClick={() => setMobileOpen(false)}
              title="New research"
            >
              <span className="new-icon">
                <Plus size={15} />
              </span>

              {!collapsed && (
                <>
                  <span>New research</span>
                  <kbd>⌘ K</kbd>
                </>
              )}
            </Link>

            {!collapsed && (
              <div className="nav-item nav-search">
                <Search size={16} />
                <span>Workspace search coming soon</span>
              </div>
            )}

            {mainLinks.map((item) => (
              <NavItem
                key={item.to}
                to={item.to}
                icon={item.icon}
                onClick={() => setMobileOpen(false)}
              >
                {!collapsed && item.label}
              </NavItem>
            ))}
          </div>

          <div className="sidebar-section history-section">
            <div className="section-heading">
              {!collapsed && (
                <span className="sidebar-label">Recent research</span>
              )}
              <span className="subtle-icon">
                <ChevronDown size={14} />
              </span>
            </div>

            {historyItems.length > 0 ? (
              historyItems.map((item) => (
                <Link
                  key={item.id}
                  to={`/research/${item.id}`}
                  onClick={() => setMobileOpen(false)}
                  className="history-link"
                  title={item.title}
                >
                  <span className="history-dot" />

                  {!collapsed && (
                    <span className="history-title">
                      {item.title}
                    </span>
                  )}
                </Link>
              ))
            ) : (
              !collapsed && (
                <div className="history-empty">
                  No research sessions yet
                </div>
              )
            )}

            {!collapsed && historyItems.length > 0 && (
              <div className="view-all-link">
                <Archive size={13} />
                Recent browser sessions
              </div>
            )}
          </div>
        </div>

        <div className="sidebar-footer">
          <NavItem
            to="/settings"
            icon={Settings2}
            onClick={() => setMobileOpen(false)}
          >
            {!collapsed && 'Settings'}
          </NavItem>

          {!collapsed && (
            <div className="help-link">
              <CircleHelp size={15} />
              ResearchAI workspace
            </div>
          )}

          <div className="profile-row">
            <div className="profile-avatar">R</div>

            {!collapsed && (
              <div className="profile-copy">
                <strong>Research user</strong>
                <span>Personal workspace</span>
              </div>
            )}
          </div>
        </div>
      </aside>
    </>
  )
}

function Topbar({ onMenu }) {
  const location = useLocation()
  const isResearch = location.pathname.startsWith('/research/')

  return (
    <header className="topbar">
      <button
        className="icon-button mobile-menu-button"
        onClick={onMenu}
        aria-label="Open navigation"
      >
        <Menu size={18} />
      </button>

      <div className="breadcrumbs">
        <span className="crumb-muted">
          {isResearch ? 'Research workspace' : 'Workspace'}
        </span>

        <span className="crumb-separator">/</span>

        <span>
          {isResearch
            ? 'Research run'
            : location.pathname === '/'
              ? 'New research'
              : location.pathname.split('/')[1]?.replace('-', ' ')}
        </span>
      </div>
    </header>
  )
}

export default function AppShell({ children }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [historyItems, setHistoryItems] = useState([])

  const location = useLocation()

  useEffect(() => {
    setHistoryItems(getRecentResearch())
  }, [location.pathname])

  return (
    <div className="app-frame min-h-screen bg-canvas">
      <Sidebar
        collapsed={collapsed}
        setCollapsed={setCollapsed}
        mobileOpen={mobileOpen}
        setMobileOpen={setMobileOpen}
        historyItems={historyItems}
      />

      <div
        className={`main-column ${
          collapsed ? 'main-column-expanded' : ''
        }`}
      >
        <Topbar onMenu={() => setMobileOpen(true)} />

        <main className="main-content w-full">
          {children}
        </main>
      </div>
    </div>
  )
}

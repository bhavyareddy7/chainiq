import SettingsPage from './Settings'
import { lazy, Suspense, useEffect, useState } from 'react'
import type { KeyboardEvent } from 'react'

import {
  LayoutDashboard,
  ShoppingCart,
  Users,
  Factory,
  Truck,
  BrainCircuit,
  GitBranch,
  MessageSquare,
  BookOpen,
  Settings,
  Search,
  Bell,
  ChevronDown,
  ArrowUpRight,
  AlertTriangle,
  Clock,
  CheckCircle2,
  Menu,
  X,
  Package,
  Activity,
  RefreshCw,
} from 'lucide-react'

import {
  ResponsiveContainer,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
} from 'recharts'

import {
  getVendors,
  getDeliveryAnalytics,
} from './api'

import type {
  Vendor,
  DeliveryAnalytics,
} from './api'

import './App.css'

// Lazy-loaded page modules

const PurchaseOrders = lazy(() => import('./PurchaseOrders'))
const VendorIntelligence = lazy(() => import('./VendorIntelligence'))
const Production = lazy(() => import('./Production'))
const ShipmentTracking = lazy(() => import('./ShipmentTracking'))
const DecisionSupport = lazy(() => import('./DecisionSupport'))
const AIPredictions = lazy(() => import('./AIPredictions'))
const AIAssistant = lazy(() => import('./AIAssistant'))
const PolicyLibrary = lazy(() => import('./PolicyLibrary'))

const navigation = [
  { label: 'Overview', icon: LayoutDashboard, section: 'WORKSPACE' },
  { label: 'Purchase Orders', icon: ShoppingCart },
  { label: 'Vendor Intelligence', icon: Users },
  { label: 'Production', icon: Factory },
  { label: 'Shipment Tracking', icon: Truck },
  { label: 'AI Predictions', icon: BrainCircuit, section: 'INTELLIGENCE' },
  { label: 'Decision Support', icon: GitBranch },
  { label: 'AI Assistant', icon: MessageSquare },
  { label: 'Policy Library', icon: BookOpen },
  { label: 'Settings', icon: Settings, section: 'SYSTEM' },
]

function App() {
  const [activePage, setActivePage] = useState('Overview')
  const [workspaceOpen, setWorkspaceOpen] = useState(false)
  const [sideMenuOpen, setSideMenuOpen] = useState(false)
  const [sideNote, setSideNote] = useState('')
  const sendAlertsNow = async () => {
    setSideNote('Working...')
    try {
      await fetch('/api/assistant/alerts/scan', { method: 'POST' })
      const res = await fetch('/api/assistant/alerts/send-pending', { method: 'POST' })
      const r = await res.json()
      setSideNote(r.sent ? 'Emailed ' + r.alert_count + ' alert(s).' : (r.reason || 'Nothing to send.'))
    } catch {
      setSideNote('Could not reach the backend.')
    }
  }
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [search, setSearch] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)

  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)

  const [vendors, setVendors] = useState<Vendor[]>([])
  const [analytics, setAnalytics] =
    useState<DeliveryAnalytics | null>(null)

  const [loading, setLoading] = useState(true)
  const [apiError, setApiError] = useState('')

  async function loadDashboard() {
    try {
      setLoading(true)

      const [vendorData, analyticsData] = await Promise.all([
        getVendors(),
        getDeliveryAnalytics(),
      ])

      setVendors(vendorData)
      setAnalytics(analyticsData)
      setApiError('')
    } catch (error) {
      setApiError(
        error instanceof Error
          ? error.message
          : 'Unable to connect to the backend API'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
  }, [])

  // Close dropdowns when clicking outside.

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      const target = event.target as HTMLElement

      if (!target.closest('.header-menu-wrapper')) {
        setNotificationsOpen(false)
        setProfileOpen(false)
      }

      if (!target.closest('.header-search-wrapper')) {
        setSearchOpen(false)
      }
    }

    document.addEventListener('mousedown', handleOutsideClick)

    return () => {
      document.removeEventListener('mousedown', handleOutsideClick)
    }
  }, [])

  // Keyboard shortcut: Ctrl + K or Cmd + K.

  useEffect(() => {
    function handleShortcut(event: globalThis.KeyboardEvent) {
      if (
        (event.ctrlKey || event.metaKey) &&
        event.key.toLowerCase() === 'k'
      ) {
        event.preventDefault()

        setSearchOpen(true)
        setNotificationsOpen(false)
        setProfileOpen(false)

        document.getElementById('global-search')?.focus()
      }

      if (event.key === 'Escape') {
        setSearchOpen(false)
        setNotificationsOpen(false)
        setProfileOpen(false)
      }
    }

    window.addEventListener('keydown', handleShortcut)

    return () => {
      window.removeEventListener('keydown', handleShortcut)
    }
  }, [])

  function closeHeaderMenus() {
    setSearchOpen(false)
    setNotificationsOpen(false)
    setProfileOpen(false)
  }

  function handleSearchKeyDown(
    event: KeyboardEvent<HTMLInputElement>
  ) {
    if (event.key === 'Escape') {
      setSearch('')
      setSearchOpen(false)
    }

    if (event.key === 'Enter' && searchResults.length > 0) {
      setActivePage('Vendor Intelligence')
      setSearchOpen(false)
    }
  }

  const activeVendors = vendors.filter(
    (vendor) => vendor.active_status === 1
  )

  const atRiskVendors = vendors.filter(
    (vendor) =>
      vendor.risk_band === 'High' ||
      vendor.risk_band === 'Critical'
  )

  const riskCounts = [
    {
      name: 'Critical',
      value: vendors.filter((v) => v.risk_band === 'Critical').length,
      fill: '#dc5555',
    },
    {
      name: 'High',
      value: vendors.filter((v) => v.risk_band === 'High').length,
      fill: '#ed9147',
    },
    {
      name: 'Medium',
      value: vendors.filter((v) => v.risk_band === 'Medium').length,
      fill: '#e5b84d',
    },
    {
      name: 'Low',
      value: vendors.filter((v) => v.risk_band === 'Low').length,
      fill: '#39a985',
    },
    {
      name: 'Unknown',
      value: vendors.filter((v) => !v.risk_band).length,
      fill: '#9ba6b5',
    },
  ].filter((item) => item.value > 0)

  const vendorChartData = vendors
    .filter((vendor) => vendor.on_time_rate !== null)
    .slice(0, 7)
    .map((vendor) => ({
      name: vendor.vendor_name,
      onTime: vendor.on_time_rate ?? 0,
    }))

  const dashboardStats = [
    {
      label: 'Total Purchase Orders',
      value: analytics
        ? (
            analytics.delivered_orders +
            analytics.open_orders
          ).toLocaleString()
        : '—',
      icon: ShoppingCart,
      color: 'blue',
      description: 'Total database orders',
    },
    {
      label: 'Active Vendors',
      value: activeVendors.length.toString(),
      icon: Users,
      color: 'purple',
      description: 'Active database vendors',
    },
    {
      label: 'On-Time Delivery',
      value:
        analytics?.on_time_rate != null
          ? `${analytics.on_time_rate.toFixed(1)}%`
          : '—',
      icon: Truck,
      color: 'green',
      description: 'Historical delivery performance',
    },
    {
      label: 'At-Risk Vendors',
      value: atRiskVendors.length.toString(),
      icon: AlertTriangle,
      color: 'orange',
      description: 'High and critical risk',
    },
  ]

  const displayedVendors = vendors
    .filter((vendor) => {
      const query = search.toLowerCase().trim()

      if (!query) return true

      return (
        vendor.vendor_name.toLowerCase().includes(query) ||
        vendor.location.toLowerCase().includes(query) ||
        vendor.category.toLowerCase().includes(query) ||
        String(vendor.vendor_id).includes(query)
      )
    })
    .slice(0, 6)

  // Global search results.

  const searchResults = vendors
    .filter((vendor) => {
      const query = search.trim().toLowerCase()

      if (!query) return false

      return (
        vendor.vendor_name.toLowerCase().includes(query) ||
        vendor.location.toLowerCase().includes(query) ||
        vendor.category.toLowerCase().includes(query) ||
        String(vendor.vendor_id).includes(query)
      )
    })
    .slice(0, 6)

  // Dynamic notifications from backend data.

  const notificationItems = [
    ...vendors
      .filter(
        (vendor) =>
          vendor.risk_band === 'High' ||
          vendor.risk_band === 'Critical'
      )
      .slice(0, 4)
      .map((vendor) => ({
        id: `vendor-${vendor.vendor_id}`,
        title: `${vendor.risk_band} vendor risk`,
        message: `${vendor.vendor_name} requires attention.`,
        type: 'warning',
      })),

    ...(analytics && analytics.overdue_orders > 0
      ? [
          {
            id: 'overdue-orders',
            title: 'Overdue purchase orders',
            message: `${analytics.overdue_orders} open orders are overdue.`,
            type: 'danger',
          },
        ]
      : []),
  ]

  return (
    <div className="app-shell">

      {/* SIDEBAR */}

      <aside className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>

        <div className="brand">

          <div className="brand-icon">
            <Activity size={23} />
          </div>

          <div>
            <h2>CHAINIQ</h2>
            <span>SUPPLY CHAIN INTELLIGENCE</span>
          </div>

          <button
            className="mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>

        </div>

        <div className="workspace" role="button" tabIndex={0} style={{ cursor: 'pointer', position: 'relative' }} onClick={() => setWorkspaceOpen((o) => !o)} onKeyDown={(e) => e.key === 'Enter' && setWorkspaceOpen((o) => !o)}>

          <div className="workspace-icon">
            <Package size={19} />
          </div>

          <div>
            <strong>Operations Hub</strong>
            <span>Enterprise Workspace</span>
          </div>

          <ChevronDown size={16} />
          {workspaceOpen && (
            <div
              style={{ position: 'absolute', top: '100%', left: 0, right: 0, zIndex: 50, background: '#fff', color: '#1c2740', border: '1px solid #e6eaf2', borderRadius: 10, padding: 6, boxShadow: '0 8px 24px rgba(0,0,0,0.12)' }}
              onClick={(e) => e.stopPropagation()}
            >
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Overview'); setWorkspaceOpen(false) }}>Overview</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Purchase Orders'); setWorkspaceOpen(false) }}>Purchase Orders</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Vendor Intelligence'); setWorkspaceOpen(false) }}>Vendor Intelligence</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Production'); setWorkspaceOpen(false) }}>Production</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Shipment Tracking'); setWorkspaceOpen(false) }}>Shipment Tracking</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('AI Assistant'); setWorkspaceOpen(false) }}>AI Assistant</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Policy Library'); setWorkspaceOpen(false) }}>Policy Library</button>
              <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Settings'); setWorkspaceOpen(false) }}>Settings</button>
            </div>
          )}
        </div>

        <nav className="sidebar-nav">

          {navigation.map((item) => {
            const Icon = item.icon

            return (
              <div key={item.label}>

                {item.section && (
                  <div className="nav-section">
                    {item.section}
                  </div>
                )}

                <button
                  className={`nav-item ${
                    activePage === item.label ? 'active' : ''
                  }`}
                  onClick={() => {
                    setActivePage(item.label)
                    setSidebarOpen(false)
                    closeHeaderMenus()
                  }}
                >
                  <Icon size={18} />

                  <span>{item.label}</span>

                  {item.label === 'Vendor Intelligence' && (
                    <span className="nav-count">
                      {vendors.length}
                    </span>
                  )}

                </button>

              </div>
            )
          })}

        </nav>

        <div className="sidebar-bottom">

          <div className="profile-card" role="button" tabIndex={0} style={{ cursor: 'pointer', position: 'relative' }} onClick={() => setSideMenuOpen((o) => !o)} onKeyDown={(e) => e.key === 'Enter' && setSideMenuOpen((o) => !o)}>
            <div className="avatar">A</div>

            <div>
              <strong>Administrator</strong>
              <span>Workspace Owner</span>
            </div>

            <ChevronDown size={16} />
            {sideMenuOpen && (
              <div
                style={{ position: 'absolute', bottom: '100%', left: 0, right: 0, marginBottom: 6, zIndex: 50, background: '#fff', color: '#1c2740', border: '1px solid #e6eaf2', borderRadius: 10, padding: 6, boxShadow: '0 8px 24px rgba(0,0,0,0.18)' }}
                onClick={(e) => e.stopPropagation()}
              >
                <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Overview'); setSideMenuOpen(false) }}>Back to Overview</button>
                <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('AI Assistant'); setSideMenuOpen(false) }}>Open AI Assistant</button>
                <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={() => { setActivePage('Settings'); setSideMenuOpen(false) }}>Settings</button>
                <div style={{ height: 1, background: '#e6eaf2', margin: '4px 0' }} />
                <button style={{ display:'block',width:'100%',textAlign:'left',padding:'8px 10px',border:0,background:'transparent',cursor:'pointer',borderRadius:6 }} onClick={sendAlertsNow}>Scan and send alerts now</button>
                {sideNote && <div style={{ padding: '6px 10px', fontSize: 12, color: '#6b7a90' }}>{sideNote}</div>}
              </div>
            )}
          </div>

        </div>

      </aside>

      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* MAIN CONTENT */}

      <main className="main-content">

        {/* TOP HEADER */}

        <header className="topbar">

          <div className="topbar-left">

            <button
              className="menu-button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={21} />
            </button>

            <div className="breadcrumb">
              Workspace
              <span>/</span>
              <strong>{activePage}</strong>
            </div>

          </div>

          {/* SEARCH → NOTIFICATIONS → ADMIN PROFILE */}

          <div className="topbar-right">

            {/* SEARCH */}

            <div className="header-search-wrapper">

              <div className="search-box">

                <Search size={17} />

                <input
                  id="global-search"
                  type="text"
                  placeholder="Search vendors..."
                  value={search}
                  onFocus={() => {
                    setSearchOpen(true)
                    setNotificationsOpen(false)
                    setProfileOpen(false)
                  }}
                  onChange={(event) => {
                    setSearch(event.target.value)
                    setSearchOpen(true)
                  }}
                  onKeyDown={handleSearchKeyDown}
                />

                {search && (
                  <button
                    className="search-clear"
                    onClick={() => {
                      setSearch('')
                      setSearchOpen(true)
                      document.getElementById('global-search')?.focus()
                    }}
                    aria-label="Clear search"
                  >
                    <X size={14} />
                  </button>
                )}

                <kbd>Ctrl K</kbd>

              </div>

              {searchOpen && (
                <div className="header-dropdown search-dropdown">

                  <div className="dropdown-heading">
                    Search Results
                  </div>

                  {!search.trim() ? (
                    <p className="dropdown-empty">
                      Search vendor names, locations, categories or IDs.
                    </p>
                  ) : searchResults.length === 0 ? (
                    <p className="dropdown-empty">
                      No matching vendors found.
                    </p>
                  ) : (
                    searchResults.map((vendor) => (
                      <button
                        key={vendor.vendor_id}
                        className="search-result"
                        onClick={() => {
                          setActivePage('Vendor Intelligence')
                          setSearchOpen(false)
                        }}
                      >

                        <div className="result-avatar">
                          {vendor.vendor_name.charAt(0)}
                        </div>

                        <div className="result-details">
                          <strong>{vendor.vendor_name}</strong>
                          <span>
                            {vendor.category} · {vendor.location}
                          </span>
                        </div>

                        <ArrowUpRight size={15} />

                      </button>
                    ))
                  )}

                  <div className="dropdown-footer">
                    Search results from your vendor database.
                  </div>

                </div>
              )}

            </div>

            {/* NOTIFICATIONS */}

            <div className="header-menu-wrapper">

              <button
                className={`icon-button ${
                  notificationsOpen ? 'header-button-active' : ''
                }`}
                onClick={() => {
                  setNotificationsOpen(!notificationsOpen)
                  setSearchOpen(false)
                  setProfileOpen(false)
                }}
                aria-label="Notifications"
                aria-expanded={notificationsOpen}
              >
                <Bell size={19} />

                {notificationItems.length > 0 && (
                  <span className="notification-dot" />
                )}

              </button>

              {notificationsOpen && (
                <div className="header-dropdown notification-dropdown">

                  <div className="dropdown-title-row">

                    <div>
                      <strong>Notifications</strong>
                      <span>
                        {notificationItems.length} active alerts
                      </span>
                    </div>

                    <Bell size={18} />

                  </div>

                  {loading ? (
                    <p className="dropdown-empty">
                      Loading notifications...
                    </p>
                  ) : notificationItems.length === 0 ? (
                    <div className="notification-empty">
                      <CheckCircle2 size={25} />
                      <strong>All clear!</strong>
                      <span>No active alerts at the moment.</span>
                    </div>
                  ) : (
                    notificationItems.map((item) => (
                      <div
                        className="notification-item"
                        key={item.id}
                      >

                        <div className={`notification-icon ${item.type}`}>
                          <AlertTriangle size={17} />
                        </div>

                        <div>
                          <strong>{item.title}</strong>
                          <p>{item.message}</p>
                        </div>

                      </div>
                    ))
                  )}

                  <button
                    className="notification-view-all"
                    onClick={() => {
                      setActivePage('Vendor Intelligence')
                      setNotificationsOpen(false)
                    }}
                  >
                    View Vendor Intelligence
                    <ArrowUpRight size={15} />
                  </button>

                </div>
              )}

            </div>

            {/* ADMIN PROFILE */}

            <div className="header-menu-wrapper">

              <button
                className={`topbar-profile ${
                  profileOpen ? 'header-button-active' : ''
                }`}
                onClick={() => {
                  setProfileOpen(!profileOpen)
                  setSearchOpen(false)
                  setNotificationsOpen(false)
                }}
                aria-label="Administrator profile"
                aria-expanded={profileOpen}
              >

                <div className="avatar">A</div>

                <div className="profile-text">
                  <strong>Administrator</strong>
                  <span>Workspace Owner</span>
                </div>

                <ChevronDown size={15} />

              </button>

              {profileOpen && (
                <div className="header-dropdown profile-dropdown">

                  <div className="profile-dropdown-header">

                    <div className="avatar">A</div>

                    <div>
                      <strong>Administrator</strong>
                      <span>Workspace Owner</span>
                    </div>

                  </div>

                  <div className="dropdown-divider" />

                  <button
                    className="profile-menu-item"
                    onClick={() => {
                      setActivePage('Settings')
                      setProfileOpen(false)
                    }}
                  >
                    <Settings size={17} />
                    Settings
                  </button>

                  <button
                    className="profile-menu-item"
                    onClick={() => {
                      setActivePage('Overview')
                      setProfileOpen(false)
                    }}
                  >
                    <LayoutDashboard size={17} />
                    Back to Overview
                  </button>

                  <div className="dropdown-divider" />

                  <div className="profile-status">
                    <span className="status-dot" />
                    Administrator account
                  </div>

                </div>
              )}

            </div>

          </div>

        </header>

        {/* PAGE ROUTING */}

        <Suspense
          fallback={
            <div className="page-container">
              <div className="panel chart-placeholder">
                <RefreshCw size={24} className="loading-spinner" />
                <p>Loading module...</p>
              </div>
            </div>
          }
        >

          {/* AI ASSISTANT */}

          {activePage === 'AI Assistant' ? (

            <AIAssistant />

          ) : activePage === 'Policy Library' ? (

            <PolicyLibrary />

          ) : activePage === 'Decision Support' ? (

            <DecisionSupport />

          ) : activePage === 'AI Predictions' ? (

            <AIPredictions />

          ) : activePage === 'Production' ? (

            <Production />

          ) : activePage === 'Shipment Tracking' ? (

            <ShipmentTracking />

          ) : activePage === 'Vendor Intelligence' ? (

            <VendorIntelligence />

          ) : activePage === 'Purchase Orders' ? (

            <PurchaseOrders />

          ) : activePage === 'Settings' ? (
            <SettingsPage />
          ) : activePage === 'Overview' ? (

            <div className="page-container">

              <section className="page-heading">

                <div>

                  <div className="eyebrow">
                    <span className="status-dot" />
                    SUPPLY CHAIN CONTROL CENTER
                  </div>

                  <h1>Overview</h1>

                  <p>
                    Monitor operations, vendor performance and supply chain risk.
                  </p>

                </div>

                <button
                  className="refresh-button"
                  onClick={loadDashboard}
                  disabled={loading}
                >
                  <RefreshCw size={16} />
                  Refresh Data
                </button>

              </section>

              {apiError ? (

                <div className="error-banner">

                  <AlertTriangle size={19} />

                  <div>
                    <strong>Backend connection failed</strong>
                    <p>{apiError}</p>
                    <span>
                      Check that your FastAPI server is running on port 8000.
                    </span>
                  </div>

                  <button onClick={loadDashboard}>
                    Retry
                  </button>

                </div>

              ) : (

                <div className="demo-banner">

                  <Activity size={17} />

                  <span>
                    {loading
                      ? 'Connecting to backend database...'
                      : 'Connected to FastAPI · MySQL demonstration data'}
                  </span>

                  {!loading && (
                    <span className="connected-label">
                      <CheckCircle2 size={14} />
                      Connected
                    </span>
                  )}

                </div>

              )}

              {/* KPI CARDS */}

              <section className="stats-grid">

                {dashboardStats.map((stat) => {
                  const Icon = stat.icon

                  return (
                    <div className="stat-card" key={stat.label}>

                      <div className="stat-top">
                        <span>{stat.label}</span>

                        <div className={`stat-icon ${stat.color}`}>
                          <Icon size={20} />
                        </div>
                      </div>

                      <div className="stat-value">
                        {loading ? '...' : stat.value}
                      </div>

                      <div className="stat-footer">
                        <span>{stat.description}</span>
                      </div>

                    </div>
                  )
                })}

              </section>

              {/* CHARTS */}

              <section className="charts-grid">

                <div className="panel delivery-panel">

                  <div className="panel-header">

                    <div>
                      <h3>Vendor Delivery Performance</h3>
                      <p>On-time delivery percentage by vendor</p>
                    </div>

                    <span className="panel-tag">LIVE DATA</span>

                  </div>

                  {loading ? (

                    <div className="chart-placeholder">
                      Loading vendor performance...
                    </div>

                  ) : vendorChartData.length === 0 ? (

                    <div className="chart-placeholder">
                      No vendor performance data available.
                    </div>

                  ) : (

                    <div className="chart-container">

                      <ResponsiveContainer width="100%" height={280}>
                        <BarChart data={vendorChartData}>

                          <CartesianGrid
                            strokeDasharray="3 3"
                            vertical={false}
                          />

                          <XAxis
                            dataKey="name"
                            tick={{ fontSize: 11 }}
                            axisLine={false}
                            tickLine={false}
                          />

                          <YAxis
                            domain={[0, 100]}
                            tick={{ fontSize: 11 }}
                            axisLine={false}
                            tickLine={false}
                          />

                          <Tooltip />

                          <Bar
                            dataKey="onTime"
                            name="On-time delivery %"
                            fill="#3678d4"
                            radius={[5, 5, 0, 0]}
                          />

                        </BarChart>
                      </ResponsiveContainer>

                    </div>

                  )}

                </div>

                <div className="panel risk-panel">

                  <div className="panel-header">
                    <div>
                      <h3>Vendor Risk Distribution</h3>
                      <p>Risk categories from database records</p>
                    </div>
                  </div>

                  {loading ? (

                    <div className="chart-placeholder">
                      Loading risk distribution...
                    </div>

                  ) : riskCounts.length === 0 ? (

                    <div className="chart-placeholder">
                      No risk data available.
                    </div>

                  ) : (

                    <>
                      <div className="risk-chart">

                        <ResponsiveContainer width="100%" height={210}>
                          <PieChart>

                            <Pie
                              data={riskCounts}
                              dataKey="value"
                              nameKey="name"
                              cx="50%"
                              cy="50%"
                              innerRadius={55}
                              outerRadius={82}
                              paddingAngle={3}
                            >
                              {riskCounts.map((entry) => (
                                <Cell
                                  key={entry.name}
                                  fill={entry.fill}
                                />
                              ))}
                            </Pie>

                            <Tooltip />

                          </PieChart>
                        </ResponsiveContainer>

                      </div>

                      <div className="risk-legend">

                        {riskCounts.map((item) => (
                          <div
                            className="risk-legend-item"
                            key={item.name}
                          >

                            <span
                              className="legend-dot"
                              style={{ background: item.fill }}
                            />

                            <span>{item.name}</span>
                            <strong>{item.value}</strong>

                          </div>
                        ))}

                      </div>
                    </>

                  )}

                </div>

              </section>

              {/* VENDOR TABLE */}

              <section className="panel vendor-panel">

                <div className="panel-header">

                  <div>
                    <h3>Vendor Intelligence</h3>
                    <p>
                      Vendor performance and risk information from your database.
                    </p>
                  </div>

                  <button
                    className="text-button"
                    onClick={() => {
                      setActivePage('Vendor Intelligence')
                      setSearch('')
                    }}
                  >
                    View Vendors
                    <ArrowUpRight size={16} />
                  </button>

                </div>

                <div className="table-wrapper">

                  <table className="vendor-table">

                    <thead>
                      <tr>
                        <th>VENDOR</th>
                        <th>CATEGORY</th>
                        <th>LOCATION</th>
                        <th>ON-TIME RATE</th>
                        <th>RISK LEVEL</th>
                        <th>ORDERS</th>
                      </tr>
                    </thead>

                    <tbody>

                      {loading ? (

                        <tr>
                          <td colSpan={6}>Loading vendor records...</td>
                        </tr>

                      ) : displayedVendors.length === 0 ? (

                        <tr>
                          <td colSpan={6}>No matching vendors found.</td>
                        </tr>

                      ) : (

                        displayedVendors.map((vendor) => (
                          <tr key={vendor.vendor_id}>

                            <td>
                              <div className="vendor-name">

                                <div className="vendor-avatar">
                                  {vendor.vendor_name.charAt(0)}
                                </div>

                                <strong>{vendor.vendor_name}</strong>

                              </div>
                            </td>

                            <td>{vendor.category}</td>
                            <td>{vendor.location}</td>

                            <td>
                              {vendor.on_time_rate !== null
                                ? `${vendor.on_time_rate.toFixed(1)}%`
                                : 'N/A'}
                            </td>

                            <td>
                              <span
                                className={`risk-badge ${
                                  vendor.risk_band?.toLowerCase() ?? 'unknown'
                                }`}
                              >
                                {vendor.risk_band ?? 'Unknown'}
                              </span>
                            </td>

                            <td>{vendor.order_count ?? 0}</td>

                          </tr>
                        ))

                      )}

                    </tbody>

                  </table>

                </div>

              </section>

              {/* OPERATIONAL SUMMARY */}

              <section className="bottom-grid">

                <div className="panel alert-panel">

                  <div className="panel-header">
                    <div>
                      <h3>Operational Alerts</h3>
                      <p>Items requiring attention</p>
                    </div>
                  </div>

                  {loading ? (

                    <div className="chart-placeholder">
                      Loading alerts...
                    </div>

                  ) : (

                    <div className="alert-list">

                      <div className="alert-item">

                        <div className="alert-icon orange">
                          <AlertTriangle size={18} />
                        </div>

                        <div>
                          <strong>High-risk vendors</strong>
                          <p>
                            {atRiskVendors.length} vendors have high or critical risk.
                          </p>
                        </div>

                      </div>

                      <div className="alert-item">

                        <div className="alert-icon red">
                          <Clock size={18} />
                        </div>

                        <div>
                          <strong>Overdue orders</strong>
                          <p>
                            {analytics?.overdue_orders ?? 0} open orders are overdue.
                          </p>
                        </div>

                      </div>

                      <div className="alert-item">

                        <div className="alert-icon green">
                          <CheckCircle2 size={18} />
                        </div>

                        <div>
                          <strong>Database connection</strong>
                          <p>Backend data successfully loaded.</p>
                        </div>

                      </div>

                    </div>

                  )}

                </div>

                <div className="panel efficiency-panel">

                  <div className="panel-header">
                    <div>
                      <h3>Delivery Summary</h3>
                      <p>Database delivery statistics</p>
                    </div>
                  </div>

                  <div className="summary-metric">
                    <span>Delivered orders</span>
                    <strong>{analytics?.delivered_orders ?? '—'}</strong>
                  </div>

                  <div className="summary-metric">
                    <span>Late orders</span>
                    <strong>{analytics?.late_orders ?? '—'}</strong>
                  </div>

                  <div className="summary-metric">
                    <span>Open orders</span>
                    <strong>{analytics?.open_orders ?? '—'}</strong>
                  </div>

                  <div className="summary-metric">
                    <span>Average delay</span>
                    <strong>
                      {analytics?.average_delay_days != null
                        ? `${analytics.average_delay_days.toFixed(2)} days`
                        : '—'}
                    </strong>
                  </div>

                  <div className="summary-metric">
                    <span>Data as of</span>
                    <strong>{analytics?.as_of ?? '—'}</strong>
                  </div>

                </div>

              </section>

              <footer className="page-footer">

                <span>
                  © 2026 CHAINIQ · Supply Chain Intelligence Platform
                </span>

                <span>
                  Backend: FastAPI · Database: MySQL · AI: Ollama
                </span>

              </footer>

            </div>

          ) : (

            <div className="page-container">

              <section className="page-heading">

                <div>
                  <div className="eyebrow">
                    <span className="status-dot" />
                    CHAINIQ WORKSPACE
                  </div>

                  <h1>{activePage}</h1>

                  <p>
                    This module is being prepared for integration with your backend.
                  </p>
                </div>

              </section>

              <div className="panel">

                <div className="chart-placeholder">
                  <Activity size={30} />
                  <p>{activePage} module is coming next.</p>
                </div>

              </div>

            </div>

          )}

        </Suspense>

      </main>

    </div>
  )
}

export default App
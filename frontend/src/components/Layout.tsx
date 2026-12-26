import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bell,
  Building2,
  CalendarDays,
  CalendarOff,
  FileSpreadsheet,
  GitBranch,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { dashboardApi } from "../api/endpoints";
import { useAuth } from "../contexts/AuthContext";
import { ROLE_LABELS, cn } from "../utils/formatters";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/employees", label: "Employees", icon: Users },
  { to: "/pods", label: "Pods & Teams", icon: Layers },
  { to: "/brands", label: "Brands", icon: Building2 },
  { to: "/processes", label: "Processes", icon: GitBranch },
  { to: "/assignments", label: "Assignments", icon: UserCheck },
  { to: "/leaves", label: "Leave Management", icon: CalendarOff },
  { to: "/holidays", label: "Holidays", icon: Sparkles },
  { to: "/roster", label: "Roster Calendar", icon: CalendarDays },
  { to: "/conflicts", label: "Coverage & Conflicts", icon: AlertTriangle },
  { to: "/reports", label: "Reports", icon: FileSpreadsheet },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const { data: summary } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => dashboardApi.summary(),
    refetchInterval: 60000,
  });

  const todayFormatted = new Date().toLocaleDateString("en-IN", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });

  const alertCount = (summary?.mandatory_conflicts || 0) + (summary?.pending_leaves || 0);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Persistent Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-64 bg-white border-r border-slate-200 flex flex-col transition-transform duration-200 lg:translate-x-0 lg:static lg:inset-auto",
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Logo */}
        <div className="h-16 px-5 border-b border-slate-200 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-indigo-900 flex items-center justify-center text-white font-bold text-sm shadow-sm">
              SR
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-900 leading-tight">Smart Roster</p>
              <p className="text-[11px] text-slate-500 leading-tight">Operations Suite</p>
            </div>
          </div>
          <button
            className="lg:hidden rounded-lg p-1 text-slate-500 hover:bg-slate-100"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-0.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-indigo-50 text-indigo-900"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate flex-1">{label}</span>
              {label === "Coverage & Conflicts" && (summary?.mandatory_conflicts || 0) > 0 && (
                <span className="rounded-full bg-rose-100 text-rose-700 text-[11px] font-semibold px-1.5 py-0.5">
                  {summary?.mandatory_conflicts}
                </span>
              )}
              {label === "Leave Management" && (summary?.pending_leaves || 0) > 0 && (
                <span className="rounded-full bg-amber-100 text-amber-800 text-[11px] font-semibold px-1.5 py-0.5">
                  {summary?.pending_leaves}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Active Roster Footnote */}
        <div className="p-3 border-t border-slate-200 bg-slate-50/70">
          <div className="flex items-center gap-2 text-xs text-slate-600">
            <ShieldCheck className="h-4 w-4 text-indigo-800 shrink-0" />
            <div className="min-w-0">
              <p className="font-medium text-slate-800 truncate">
                {summary?.active_roster_name || "No active roster"}
              </p>
              <p className="text-[11px] text-slate-500">
                {summary?.active_roster_id
                  ? `${summary.coverage_percentage}% coverage · ${summary.active_roster_status}`
                  : "Generate a monthly roster"}
              </p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Header */}
        <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-20 shrink-0">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-xs font-medium text-slate-500 bg-slate-100 px-2.5 py-1 rounded-md hidden sm:inline-block">
              {todayFormatted}
            </span>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            {/* Notifications */}
            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                className="relative rounded-lg p-2 text-slate-600 hover:bg-slate-100"
                aria-label="Operational notifications"
              >
                <Bell className="h-4 w-4" />
                {alertCount > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 h-4 min-w-[16px] px-1 rounded-full bg-rose-600 text-[10px] font-semibold text-white flex items-center justify-center">
                    {alertCount > 99 ? "99+" : alertCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-72 rounded-xl border border-slate-200 bg-white shadow-lg p-3 z-30">
                  <p className="text-xs font-semibold text-slate-900 mb-2">Operational Alerts</p>
                  <div className="space-y-2 text-xs">
                    <button
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/conflicts");
                      }}
                      className="w-full text-left rounded-lg border border-slate-100 p-2.5 hover:bg-slate-50"
                    >
                      <p className="font-medium text-slate-900">
                        {summary?.mandatory_conflicts || 0} Mandatory Conflicts Open
                      </p>
                      <p className="text-slate-500 mt-0.5">Review coverage gaps before publishing roster.</p>
                    </button>
                    <button
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/leaves");
                      }}
                      className="w-full text-left rounded-lg border border-slate-100 p-2.5 hover:bg-slate-50"
                    >
                      <p className="font-medium text-slate-900">
                        {summary?.pending_leaves || 0} Pending Leave Requests
                      </p>
                      <p className="text-slate-500 mt-0.5">Pending leaves are planning risks until approved.</p>
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Profile Menu */}
            <div className="relative">
              <button
                onClick={() => {
                  setProfileOpen((v) => !v);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 hover:bg-slate-100 transition-colors"
              >
                <div className="h-8 w-8 rounded-full bg-indigo-900 text-white text-xs font-semibold flex items-center justify-center">
                  {user?.full_name?.slice(0, 2).toUpperCase() || "SR"}
                </div>
                <div className="hidden md:block text-left">
                  <p className="text-xs font-semibold text-slate-900 leading-tight">{user?.full_name}</p>
                  <p className="text-[11px] text-slate-500 leading-tight">
                    {user ? ROLE_LABELS[user.role] || user.role : ""}
                  </p>
                </div>
              </button>
              {profileOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-xl border border-slate-200 bg-white shadow-lg p-2 z-30 text-sm">
                  <div className="px-2.5 py-2 border-b border-slate-100 mb-1">
                    <p className="font-medium text-slate-900 truncate">{user?.full_name}</p>
                    <p className="text-xs text-slate-500 truncate">{user?.email}</p>
                  </div>
                  <button
                    onClick={() => {
                      setProfileOpen(false);
                      navigate("/settings");
                    }}
                    className="w-full flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs text-slate-700 hover:bg-slate-100"
                  >
                    <Settings className="h-3.5 w-3.5" /> Settings & Rules
                  </button>
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs text-rose-700 hover:bg-rose-50"
                  >
                    <LogOut className="h-3.5 w-3.5" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Container */}
        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

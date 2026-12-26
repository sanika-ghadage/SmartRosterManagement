import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Building2,
  CalendarCheck,
  CalendarOff,
  CheckCircle2,
  Clock,
  GitBranch,
  Layers,
  ShieldAlert,
  UserCheck,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { dashboardApi } from "../api/endpoints";
import { Card, CardHeader } from "../components/ui/Card";
import { StatCard } from "../components/ui/StatCard";
import { Badge, severityVariant, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { LoadingSpinner } from "../components/ui/StateViews";
import { formatDate } from "../utils/formatters";

export function DashboardPage() {
  const navigate = useNavigate();

  const { data: summary, isLoading: sumLoading } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => dashboardApi.summary(),
  });
  const { data: analytics, isLoading: anaLoading } = useQuery({
    queryKey: ["dashboard-analytics"],
    queryFn: () => dashboardApi.analytics(),
  });

  if (sumLoading || anaLoading || !summary || !analytics) {
    return <LoadingSpinner label="Computing operational metrics from PostgreSQL..." />;
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Operations Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Real-time workforce coverage, scheduling conflicts, and resource distribution
            {summary.active_roster_name ? ` · ${summary.active_roster_name}` : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {summary.active_roster_status && (
            <Badge variant={statusVariant(summary.active_roster_status)}>{summary.active_roster_status}</Badge>
          )}
          <Button variant="secondary" size="sm" onClick={() => navigate("/conflicts")}>
            View Conflicts
          </Button>
          <Button size="sm" onClick={() => navigate("/roster")}>
            Open Roster Calendar
          </Button>
        </div>
      </div>

      {/* 10 Summary Cards (Strictly DB-computed) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        <StatCard
          label="Total Employees"
          value={summary.total_employees}
          sublabel="All employee records"
          icon={<Users className="h-4 w-4" />}
          tone="navy"
          onClick={() => navigate("/employees")}
        />
        <StatCard
          label="Active Employees"
          value={summary.active_employees}
          sublabel="Available for scheduling"
          icon={<UserCheck className="h-4 w-4" />}
          tone="success"
          onClick={() => navigate("/employees")}
        />
        <StatCard
          label="Total Brands"
          value={summary.total_brands}
          sublabel="Active D2C accounts"
          icon={<Building2 className="h-4 w-4" />}
          tone="navy"
          onClick={() => navigate("/brands")}
        />
        <StatCard
          label="Operational Pods"
          value={summary.total_pods}
          sublabel="Lead-managed teams"
          icon={<Layers className="h-4 w-4" />}
          onClick={() => navigate("/pods")}
        />
        <StatCard
          label="Processes"
          value={summary.total_processes}
          sublabel="Configurable queues"
          icon={<GitBranch className="h-4 w-4" />}
          onClick={() => navigate("/processes")}
        />
        <StatCard
          label="Working Today"
          value={summary.working_today}
          sublabel={`Ref: ${formatDate(summary.reference_date)}`}
          icon={<CalendarCheck className="h-4 w-4" />}
          tone="navy"
          onClick={() => navigate("/roster")}
        />
        <StatCard
          label="On Leave"
          value={summary.on_leave_today}
          sublabel={`${summary.pending_leaves} pending requests`}
          icon={<CalendarOff className="h-4 w-4" />}
          tone="warning"
          onClick={() => navigate("/leaves")}
        />
        <StatCard
          label="On Weekly Off"
          value={summary.on_weekly_off_today}
          sublabel="Scheduled rest day"
          icon={<Clock className="h-4 w-4" />}
          onClick={() => navigate("/roster")}
        />
        <StatCard
          label="Scheduling Conflicts"
          value={summary.total_conflicts}
          sublabel={`${summary.mandatory_conflicts} mandatory open`}
          icon={<AlertTriangle className="h-4 w-4" />}
          tone={summary.mandatory_conflicts > 0 ? "danger" : "success"}
          onClick={() => navigate("/conflicts")}
        />
        <StatCard
          label="Coverage Rate"
          value={`${summary.coverage_percentage.toFixed(1)}%`}
          sublabel={summary.mandatory_conflicts === 0 ? "Ready to publish" : "Gaps need attention"}
          icon={<CheckCircle2 className="h-4 w-4" />}
          tone={summary.coverage_percentage >= 98 ? "success" : summary.coverage_percentage >= 90 ? "warning" : "danger"}
          onClick={() => navigate("/conflicts")}
        />
      </div>

      {/* 6 Analytics Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader title="1. Employee Distribution by Pod" subtitle="Active headcount grouped per operational pod" />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.employees_by_pod}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="code" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="employees" fill="#1e3a8a" radius={[4, 4, 0, 0]} name="Employees" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="2. Employee Allocation by Brand" subtitle="Includes primary & designated backup resources" />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.employees_by_brand}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="code" tick={{ fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={45} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="employees" fill="#4f46e5" radius={[4, 4, 0, 0]} name="Assigned Employees" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="3. Process-wise Employee Distribution" subtitle="Active employees assigned per operational queue" />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.employees_by_process} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12 }} />
                <YAxis type="category" dataKey="code" width={55} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="employees" fill="#0d9488" radius={[0, 4, 4, 0]} name="Employees" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="4. Working vs Off vs Leave Distribution" subtitle="Employee-days across the active monthly roster" />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={analytics.working_vs_off.filter((d) => d.value > 0)}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={82}
                  paddingAngle={2}
                >
                  {analytics.working_vs_off
                    .filter((d) => d.value > 0)
                    .map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="5. Daily Staffing Levels" subtitle="Required vs covered process slots across the month" />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={analytics.daily_staffing}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="required" stroke="#64748b" strokeWidth={2} dot={false} name="Required Slots" />
                <Line type="monotone" dataKey="covered" stroke="#1e3a8a" strokeWidth={2} dot={false} name="Covered Slots" />
                <Line type="monotone" dataKey="gap" stroke="#dc2626" strokeWidth={1.5} dot={false} name="Gaps" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="6. Coverage Percentage by Brand" subtitle="Percentage of required brand-process slots covered" />
          <div className="h-64 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.coverage_by_brand}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="code" tick={{ fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={45} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} unit="%" />
                <Tooltip formatter={(val: number) => [`${val.toFixed(1)}%`, "Coverage"]} />
                <Bar dataKey="coverage_percentage" name="Coverage %" radius={[4, 4, 0, 0]}>
                  {analytics.coverage_by_brand.map((b) => (
                    <Cell
                      key={b.id}
                      fill={b.coverage_percentage >= 100 ? "#059669" : b.coverage_percentage >= 90 ? "#d97706" : "#dc2626"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Operational Alerts (clickable cards) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card>
          <CardHeader
            title="Understaffed Brands & Process Gaps"
            subtitle="Click any item to inspect conflicts"
          />
          <div className="p-4 space-y-2.5 max-h-80 overflow-y-auto">
            {analytics.alerts.understaffed_brands.length === 0 && analytics.alerts.process_gaps.length === 0 ? (
              <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg p-3">
                All active brands and processes meet minimum staffing requirements.
              </p>
            ) : (
              <>
                {analytics.alerts.understaffed_brands.map((b) => (
                  <button
                    key={`b-${b.id}`}
                    onClick={() => navigate("/conflicts")}
                    className="w-full text-left flex items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50/60 px-3 py-2.5 hover:bg-rose-50"
                  >
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-rose-900 truncate">{b.name}</p>
                      <p className="text-[11px] text-rose-700">
                        {b.gap_slots} uncovered slot(s) across {b.gap_days_count} day(s)
                      </p>
                    </div>
                    <Badge variant="danger">{b.coverage_percentage.toFixed(1)}%</Badge>
                  </button>
                ))}
                {analytics.alerts.process_gaps.map((p) => (
                  <button
                    key={`p-${p.id}`}
                    onClick={() => navigate("/conflicts")}
                    className="w-full text-left flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50/60 px-3 py-2 hover:bg-amber-50"
                  >
                    <div>
                      <p className="text-xs font-medium text-amber-900">{p.name} ({p.code})</p>
                      <p className="text-[11px] text-amber-700">{p.gap_slots} missing slot(s)</p>
                    </div>
                    <Badge variant="warning">{p.coverage_percentage.toFixed(1)}%</Badge>
                  </button>
                ))}
              </>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Unresolved Conflicts & Overlaps" subtitle="Mandatory issues block roster publication" />
          <div className="p-4 space-y-2 max-h-80 overflow-y-auto">
            {analytics.alerts.open_conflicts.length === 0 ? (
              <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg p-3">
                Zero unresolved conflicts in the current roster.
              </p>
            ) : (
              analytics.alerts.open_conflicts.map((c) => (
                <button
                  key={c.id}
                  onClick={() => navigate("/conflicts")}
                  className="w-full text-left rounded-lg border border-slate-200 px-3 py-2 hover:border-indigo-300 hover:bg-slate-50"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[11px] font-medium text-slate-500">{formatDate(c.date)}</span>
                    <div className="flex gap-1">
                      <Badge variant={severityVariant(c.severity)}>{c.severity}</Badge>
                      {c.is_mandatory && <ShieldAlert className="h-3.5 w-3.5 text-rose-600" />}
                    </div>
                  </div>
                  <p className="text-xs text-slate-800 line-clamp-2">{c.description}</p>
                </button>
              ))
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Upcoming Leaves" subtitle="Approved & pending leave requests (next 45 days)" />
          <div className="p-4 space-y-2 max-h-80 overflow-y-auto">
            {analytics.alerts.upcoming_leaves.length === 0 ? (
              <p className="text-xs text-slate-500">No upcoming leaves in the next 45 days.</p>
            ) : (
              analytics.alerts.upcoming_leaves.map((lv) => (
                <button
                  key={lv.id}
                  onClick={() => navigate("/leaves")}
                  className="w-full text-left flex items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 hover:border-indigo-300 hover:bg-slate-50"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-slate-900 truncate">{lv.employee_name}</p>
                    <p className="text-[11px] text-slate-500">
                      {lv.leave_type} · {formatDate(lv.start_date)} – {formatDate(lv.end_date)}
                    </p>
                  </div>
                  <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
                </button>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}

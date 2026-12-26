import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, Mail, Phone } from "lucide-react";
import { assignmentsApi, availabilityApi, employeesApi, leavesApi } from "../api/endpoints";
import { Badge, statusVariant } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { LoadingSpinner } from "../components/ui/StateViews";
import { formatDate, formatWeekday } from "../utils/formatters";

export function EmployeeDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const empId = Number(id);

  const { data: employee, isLoading } = useQuery({
    queryKey: ["employee", empId],
    queryFn: () => employeesApi.get(empId),
    enabled: Boolean(empId),
  });
  const { data: assignments = [] } = useQuery({
    queryKey: ["assignments", empId],
    queryFn: () => assignmentsApi.list({ employee_id: empId }),
    enabled: Boolean(empId),
  });
  const { data: leaves = [] } = useQuery({
    queryKey: ["leaves", empId],
    queryFn: () => leavesApi.list({ employee_id: empId }),
    enabled: Boolean(empId),
  });
  const { data: overrides = [] } = useQuery({
    queryKey: ["availability", empId],
    queryFn: () => availabilityApi.list({ employee_id: empId }),
    enabled: Boolean(empId),
  });

  if (isLoading || !employee) return <LoadingSpinner label="Loading employee profile..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button variant="secondary" size="sm" icon={<ArrowLeft className="h-4 w-4" />} onClick={() => navigate("/employees")}>
            Back
          </Button>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-semibold text-slate-900">{employee.full_name}</h1>
              {employee.is_pod_lead && <Badge variant="navy">Pod Lead</Badge>}
              <Badge variant={employee.is_active ? statusVariant(employee.availability_status) : "neutral"}>
                {employee.is_active ? employee.availability_status : "INACTIVE"}
              </Badge>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {employee.employee_code} · {employee.designation} · {employee.pod_name || "Unassigned Pod"}
            </p>
          </div>
        </div>
        <Button size="sm" icon={<CalendarDays className="h-4 w-4" />} onClick={() => navigate(`/roster?view=employee&employeeId=${employee.id}`)}>
          View Monthly Schedule
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="p-5 space-y-3 text-sm">
          <h3 className="text-sm font-semibold text-slate-900">Profile & Preferences</h3>
          <div className="space-y-2 text-xs text-slate-600">
            <p className="flex items-center gap-2"><Mail className="h-3.5 w-3.5 text-slate-400" /> {employee.email}</p>
            <p className="flex items-center gap-2"><Phone className="h-3.5 w-3.5 text-slate-400" /> {employee.phone || "—"}</p>
          </div>
          <dl className="grid grid-cols-2 gap-3 pt-3 border-t border-slate-100 text-xs">
            <div><dt className="text-slate-500">Department</dt><dd className="font-medium text-slate-900">{employee.department}</dd></div>
            <div><dt className="text-slate-500">Joining Date</dt><dd className="font-medium text-slate-900">{formatDate(employee.joining_date)}</dd></div>
            <div><dt className="text-slate-500">Employment</dt><dd className="font-medium text-slate-900">{employee.employment_type}</dd></div>
            <div><dt className="text-slate-500">Preferred Off</dt><dd className="font-medium text-slate-900">{formatWeekday(employee.preferred_weekly_off)}</dd></div>
            <div><dt className="text-slate-500">Max Days / Week</dt><dd className="font-medium text-slate-900">{employee.max_working_days_per_week} days</dd></div>
            <div><dt className="text-slate-500">Max Slots / Day</dt><dd className="font-medium text-slate-900">{employee.max_assignments_per_day} processes</dd></div>
          </dl>
          <div className="pt-3 border-t border-slate-100">
            <p className="text-xs text-slate-500 mb-1.5">Process Skills</p>
            <div className="flex flex-wrap gap-1.5">
              {employee.skills.map((s) => (
                <Badge key={s.process_id} variant="info">{s.process_code} · {s.proficiency_level}</Badge>
              ))}
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Brand & Process Assignments" subtitle={`${assignments.length} configured allocation(s)`} />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Brand</th>
                  <th className="px-4 py-2.5">Process</th>
                  <th className="px-4 py-2.5">Role</th>
                  <th className="px-4 py-2.5">Shift</th>
                  <th className="px-4 py-2.5">Effective</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {assignments.map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{a.brand_name}</td>
                    <td className="px-4 py-2.5">{a.process_name} ({a.process_code})</td>
                    <td className="px-4 py-2.5"><Badge variant={a.responsibility_type === "PRIMARY" ? "navy" : "neutral"}>{a.responsibility_type}</Badge></td>
                    <td className="px-4 py-2.5">{a.shift}</td>
                    <td className="px-4 py-2.5">{formatDate(a.effective_start_date)} – {a.effective_end_date ? formatDate(a.effective_end_date) : "Ongoing"}</td>
                    <td className="px-4 py-2.5"><Badge variant={statusVariant(a.status)}>{a.status}</Badge></td>
                  </tr>
                ))}
                {assignments.length === 0 && (
                  <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-500">No assignments yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader title="Leave History" subtitle={`${leaves.length} leave record(s)`} />
          <div className="p-4 space-y-2">
            {leaves.map((lv) => (
              <div key={lv.id} className="flex items-center justify-between border border-slate-200 rounded-lg px-3 py-2 text-xs">
                <div>
                  <p className="font-medium text-slate-900">{lv.leave_type} · {formatDate(lv.start_date)} – {formatDate(lv.end_date)}</p>
                  <p className="text-slate-500">{lv.reason || "No reason specified"}</p>
                </div>
                <Badge variant={statusVariant(lv.status)}>{lv.status}</Badge>
              </div>
            ))}
            {leaves.length === 0 && <p className="text-xs text-slate-500">No leave requests recorded.</p>}
          </div>
        </Card>
        <Card>
          <CardHeader title="Availability Overrides" subtitle="Date-specific unavailability / limited shift flags" />
          <div className="p-4 space-y-2">
            {overrides.map((ov) => (
              <div key={ov.id} className="flex items-center justify-between border border-slate-200 rounded-lg px-3 py-2 text-xs">
                <div>
                  <p className="font-medium text-slate-900">{formatDate(ov.date)}</p>
                  <p className="text-slate-500">{ov.reason || "Availability override"}</p>
                </div>
                <Badge variant={statusVariant(ov.status)}>{ov.status}</Badge>
              </div>
            ))}
            {overrides.length === 0 && <p className="text-xs text-slate-500">No date-specific overrides.</p>}
          </div>
        </Card>
      </div>
    </div>
  );
}

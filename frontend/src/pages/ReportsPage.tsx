import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileSpreadsheet } from "lucide-react";
import { brandsApi, podsApi, reportsApi, rostersApi } from "../api/endpoints";
import { useToast } from "../contexts/ToastContext";
import { extractErrorMessage } from "../api/client";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { LoadingSpinner } from "../components/ui/StateViews";

const REPORT_TYPES = [
  { key: "attendance", label: "Monthly Attendance Summary", desc: "Working days, slots, offs, leaves, comp-offs & holidays per employee" },
  { key: "brand_coverage", label: "Brand-Wise Coverage Report", desc: "Required vs covered slots, gaps, and coverage % per D2C brand" },
  { key: "process_staffing", label: "Process-Wise Staffing Report", desc: "Staffing fulfillment across CS, ACC, Retention, NDR, and custom processes" },
  { key: "pod_workload", label: "Pod-Wise Workload Report", desc: "Team size, working days, average workload, and weekly offs per pod" },
  { key: "weekly_off_distribution", label: "Weekly-Off Distribution", desc: "Fairness matrix comparing preferred vs scheduled weekday offs" },
  { key: "leave_summary", label: "Leave Summary", desc: "All leave requests overlapping the selected roster month" },
  { key: "conflicts", label: "Conflict & Gap Report", desc: "Mandatory violations, warnings, descriptions, and suggested resolutions" },
  { key: "monthly_roster", label: "Full Monthly Roster Export", desc: "Complete date-by-date roster entries with shift, brand, process, and source" },
];

export function ReportsPage() {
  const toast = useToast();
  const [reportType, setReportType] = useState("attendance");
  const [rosterId, setRosterId] = useState<string>("");
  const [podId, setPodId] = useState<string>("");
  const [brandId, setBrandId] = useState<string>("");
  const [exporting, setExporting] = useState<string | null>(null);

  const { data: rosters = [] } = useQuery({ queryKey: ["rosters"], queryFn: () => rostersApi.list() });
  const { data: pods = [] } = useQuery({ queryKey: ["pods"], queryFn: podsApi.list });
  const { data: brands = [] } = useQuery({ queryKey: ["brands"], queryFn: brandsApi.list });

  const params = {
    roster_id: rosterId ? Number(rosterId) : rosters[0]?.id,
    pod_id: podId ? Number(podId) : undefined,
    brand_id: brandId ? Number(brandId) : undefined,
  };

  const { data: preview, isLoading } = useQuery({
    queryKey: ["report-preview", reportType, params.roster_id, params.pod_id, params.brand_id],
    queryFn: () => reportsApi.preview(reportType, params),
    enabled: Boolean(rosters.length > 0),
  });

  const handleExport = async (format: "csv" | "xlsx") => {
    setExporting(format);
    try {
      await reportsApi.exportFile(reportType, format, params);
      toast.success(`Exported ${reportType}.${format} successfully`);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Reports & Exports</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Live database-generated operational reports exportable to CSV and Excel (.xlsx)
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" icon={<Download className="h-3.5 w-3.5" />} loading={exporting === "csv"} onClick={() => handleExport("csv")}>
            Export CSV
          </Button>
          <Button size="sm" icon={<FileSpreadsheet className="h-3.5 w-3.5" />} loading={exporting === "xlsx"} onClick={() => handleExport("xlsx")}>
            Export Excel (.xlsx)
          </Button>
        </div>
      </div>

      {/* Report Selector Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {REPORT_TYPES.map((r) => (
          <button
            key={r.key}
            onClick={() => setReportType(r.key)}
            className={`text-left rounded-xl border p-3.5 transition-colors ${
              reportType === r.key
                ? "border-indigo-900 bg-indigo-50/60"
                : "border-slate-200 bg-white hover:border-slate-300"
            }`}
          >
            <p className="text-xs font-semibold text-slate-900">{r.label}</p>
            <p className="text-[11px] text-slate-500 mt-1 line-clamp-2">{r.desc}</p>
          </button>
        ))}
      </div>

      {/* Filters */}
      <Card className="p-3.5">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <select value={rosterId} onChange={(e) => setRosterId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white">
            {rosters.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
          <select value={podId} onChange={(e) => setPodId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white">
            <option value="">All Pods</option>
            {pods.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select value={brandId} onChange={(e) => setBrandId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white">
            <option value="">All Brands</option>
            {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </div>
      </Card>

      {/* Live Preview Table */}
      <Card className="overflow-hidden">
        <CardHeader
          title={preview?.title || "Report Preview"}
          subtitle={preview ? `Showing ${preview.rows.length} of ${preview.total_rows} row(s)` : undefined}
        />
        {isLoading ? (
          <LoadingSpinner label="Generating report from PostgreSQL..." />
        ) : (
          <div className="overflow-x-auto max-h-[520px]">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 text-slate-600 uppercase font-semibold">
                <tr>
                  {(preview?.headers || []).map((h) => (
                    <th key={h} className="px-3.5 py-2.5 whitespace-nowrap">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(preview?.rows || []).map((row, rIdx) => (
                  <tr key={rIdx} className="hover:bg-slate-50/70">
                    {row.map((cell, cIdx) => (
                      <td key={cIdx} className="px-3.5 py-2 whitespace-nowrap text-slate-700">
                        {String(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

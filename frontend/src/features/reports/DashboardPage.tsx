import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Users, UserCheck, Receipt, HeartHandshake, MessageSquare, Landmark, MoonStar } from "lucide-react";
import { api, formatLkr } from "../../lib/api";
import { useAuth } from "../auth/AuthContext";

interface DashboardData {
  timezone: string;
  generated_at: string;
  mosque: { name: string; address: string; reg_no: string };
  counts: {
    households: number;
    living_members: number;
    deceased_members: number;
    zakat_eligible_households: number;
    sandha_collected_this_month: string;
    unpaid_sandha_assessments: number;
    janaza_this_year: number;
    pending_sms: number;
  };
  funds: Array<{ code: string; name: string; credits: string; debits: string; balance: string }>;
  latest_qurbani: {
    id: number;
    name: string;
    status: string;
    total_allocations: number;
    claimed_count: number;
  } | null;
}

export const DashboardPage: React.FC = () => {
  const { hasRole } = useAuth();
  const { data, isLoading } = useQuery<DashboardData>({
    queryKey: ["dashboard"],
    queryFn: async () => (await api.get("/ops/dashboard/")).data,
  });

  if (isLoading || !data) {
    return <div className="text-sm text-slate-500">Loading dashboard metrics...</div>;
  }

  const statCards = [
    { label: "Active Households", value: data.counts.households, icon: Users, color: "text-emerald-700 bg-emerald-50" },
    { label: "Living Members", value: data.counts.living_members, icon: UserCheck, color: "text-teal-700 bg-teal-50" },
    { label: "Zakat-Eligible HH", value: data.counts.zakat_eligible_households, icon: Landmark, color: "text-amber-700 bg-amber-50" },
    { label: "Sandha (This Month)", value: formatLkr(data.counts.sandha_collected_this_month), icon: Receipt, color: "text-sky-700 bg-sky-50" },
    { label: "Unpaid Sandha Months", value: data.counts.unpaid_sandha_assessments, icon: Receipt, color: "text-rose-700 bg-rose-50" },
    { label: "Janaza (This Year)", value: data.counts.janaza_this_year, icon: HeartHandshake, color: "text-slate-700 bg-slate-100" },
    { label: "Pending SMS Outbox", value: data.counts.pending_sms, icon: MessageSquare, color: "text-indigo-700 bg-indigo-50" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{data.mosque.name}</h1>
          <p className="text-sm text-slate-500">
            {data.mosque.address} · Reg: {data.mosque.reg_no} · {data.timezone}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((s) => {
          const Icon = s.icon;
          return (
            <div key={s.label} className="card flex items-center gap-4 p-4">
              <div className={`rounded-xl p-3 ${s.color}`}>
                <Icon className="h-5 w-5" />
              </div>
              <div>
                <div className="text-xs font-medium text-slate-500">{s.label}</div>
                <div className="text-xl font-bold text-slate-900">{s.value}</div>
              </div>
            </div>
          );
        })}
      </div>

      {hasRole(["SUPER_ADMIN", "TREASURER"]) && data.funds.length > 0 && (
        <div className="card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              Segregated Fund Balances (Strictly Isolated — No Cross-Fund Transfers)
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {data.funds.map((f) => (
              <div key={f.code} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="text-xs font-semibold uppercase tracking-wide text-emerald-800">{f.code}</div>
                <div className="mt-1 text-lg font-bold text-slate-900">{formatLkr(f.balance)}</div>
                <div className="mt-2 flex justify-between text-[11px] text-slate-500">
                  <span>In: {Number(f.credits).toLocaleString()}</span>
                  <span>Out: {Number(f.debits).toLocaleString()}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.latest_qurbani && (
        <div className="card flex items-center justify-between p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-emerald-50 p-3 text-emerald-700">
              <MoonStar className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-900">
                Latest Qurbani Campaign: {data.latest_qurbani.name}
              </div>
              <div className="text-xs text-slate-500">
                Status: {data.latest_qurbani.status} · Claimed: {data.latest_qurbani.claimed_count} /{" "}
                {data.latest_qurbani.total_allocations} parcels
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

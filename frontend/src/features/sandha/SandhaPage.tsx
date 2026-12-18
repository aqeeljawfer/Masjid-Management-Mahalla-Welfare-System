import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Printer, Send, Play, Plus, X } from "lucide-react";
import { api, formatLkr } from "../../lib/api";
import { Household, Paginated, SandhaPayment } from "../../types";
import { useAuth } from "../auth/AuthContext";

interface ThermalReceipt {
  paper_width_mm: number;
  mosque: { name: string; address: string; phone: string; reg_no: string };
  receipt_no: string;
  tx_no: string;
  payment_date: string;
  printed_at_colombo: string;
  household_id: string;
  head_name: string;
  street_zone: string;
  payment_type: string;
  payment_method: string;
  months_covered: Array<{ year: number; month: number; amount: string }>;
  total_amount: string;
  collected_by: string;
  notes: string;
}

export const SandhaPage: React.FC = () => {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const now = new Date();
  const [householdId, setHouseholdId] = useState("");
  const [paymentType, setPaymentType] = useState<"CURRENT" | "ADVANCE" | "ARREARS">("CURRENT");
  const [paymentMethod, setPaymentMethod] = useState<"CASH" | "BANK" | "CHECK">("CASH");
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [monthCount, setMonthCount] = useState(1);
  const [notes, setNotes] = useState("");
  const [receipt, setReceipt] = useState<ThermalReceipt | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const [newFee, setNewFee] = useState("");
  const [newThreshold, setNewThreshold] = useState("");

  const { data: settings } = useQuery<{ standard_fee_lkr: string; arrears_threshold_months: number }>({
    queryKey: ["sandha-settings"],
    queryFn: async () => (await api.get("/sandha/settings/")).data,
  });

  const { data: households } = useQuery<Paginated<Household>>({
    queryKey: ["households-select"],
    queryFn: async () => (await api.get("/households/", { params: { page_size: 200 } })).data,
  });

  const { data: payments } = useQuery<Paginated<SandhaPayment>>({
    queryKey: ["sandha-payments"],
    queryFn: async () => (await api.get("/sandha/payments/")).data,
  });

  const { data: defaulters } = useQuery<{
    threshold_months: number;
    defaulters: Array<{
      household_id: string;
      head_name: string;
      phone: string;
      preferred_language: string;
      arrears_months: number;
      total_due: string;
    }>;
  }>({
    queryKey: ["sandha-defaulters"],
    queryFn: async () => (await api.get("/sandha/defaulters/")).data,
  });

  const recordPayment = useMutation({
    mutationFn: async () => {
      const periods = [];
      let y = Number(year);
      let m = Number(month);
      for (let i = 0; i < Number(monthCount); i++) {
        periods.push({ year: y, month: m });
        m += 1;
        if (m > 12) {
          m = 1;
          y += 1;
        }
      }
      return (
        await api.post<SandhaPayment>("/sandha/payments/", {
          household: Number(householdId),
          payment_type: paymentType,
          payment_method: paymentMethod,
          periods,
          notes,
        })
      ).data;
    },
    onSuccess: async (created) => {
      qc.invalidateQueries({ queryKey: ["sandha-payments"] });
      qc.invalidateQueries({ queryKey: ["sandha-defaulters"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setMessage(`Recorded receipt ${created.receipt_no} (${formatLkr(created.total_amount)})`);
      setError("");
      setNotes("");
      const r = await api.get<ThermalReceipt>(`/sandha/payments/${created.id}/thermal-receipt/`);
      setReceipt(r.data);
    },
    onError: (err: any) => setError(err.response?.data?.detail || "Payment failed."),
  });

  const runJob = useMutation({
    mutationFn: async () =>
      (await api.post("/sandha/assessments/run-monthly-job/", { year, month })).data,
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["sandha-defaulters"] });
      setMessage(
        `Monthly job ${res.year}-${String(res.month).padStart(2, "0")}: ${res.created_assessments} created, ${res.exempt_assessments} exempt, ${res.already_existed} skipped.`
      );
    },
  });

  const sendReminders = useMutation({
    mutationFn: async () => (await api.post("/sandha/send-reminders/", {})).data,
    onSuccess: (res) => {
      setMessage(`Queued ${res.total_queued} trilingual SMS reminders (Batch ${res.batch_no}).`);
    },
  });

  const updateTier = useMutation({
    mutationFn: async () =>
      (
        await api.post("/sandha/settings/", {
          standard_fee_lkr: newFee || settings?.standard_fee_lkr,
          arrears_threshold_months: newThreshold ? Number(newThreshold) : settings?.arrears_threshold_months,
        })
      ).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["sandha-settings"] });
      setMessage("Updated Sandha fee tier & arrears threshold.");
      setNewFee("");
      setNewThreshold("");
    },
  });

  const openReceipt = async (id: number) => {
    const r = await api.get<ThermalReceipt>(`/sandha/payments/${id}/thermal-receipt/`);
    setReceipt(r.data);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Sandha Contributions</h1>
          <p className="text-sm text-slate-500">
            Standard fee: {formatLkr(settings?.standard_fee_lkr || "1000.00")} · Reminder threshold: &gt;
            {settings?.arrears_threshold_months || 3} months
          </p>
        </div>
        {hasRole(["SUPER_ADMIN", "TREASURER"]) && (
          <div className="flex flex-wrap gap-2">
            <button className="btn-secondary text-xs" onClick={() => runJob.mutate()}>
              <Play className="h-3.5 w-3.5" /> Run Monthly Job
            </button>
            <button className="btn-primary text-xs" onClick={() => sendReminders.mutate()}>
              <Send className="h-3.5 w-3.5" /> Send EN/SI/TA Reminders
            </button>
          </div>
        )}
      </div>

      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">{message}</div>}
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">{error}</div>}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Collect Payment Form */}
        <div className="card p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Plus className="h-4 w-4 text-emerald-700" /> Record Sandha Payment
          </h2>
          <div>
            <label className="text-xs font-medium text-slate-600">Household *</label>
            <select className="input-field mt-1" value={householdId} onChange={(e) => setHouseholdId(e.target.value)}>
              <option value="">Select household...</option>
              {households?.results
                .filter((h) => h.sandha_status !== "EXEMPT")
                .map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.household_id} — {h.head_name} ({formatLkr(h.effective_monthly_fee)}/mo)
                  </option>
                ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Type</label>
              <select className="input-field mt-1" value={paymentType} onChange={(e) => setPaymentType(e.target.value as any)}>
                <option value="CURRENT">Current</option>
                <option value="ADVANCE">Advance</option>
                <option value="ARREARS">Arrears</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Method</label>
              <select className="input-field mt-1" value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value as any)}>
                <option value="CASH">Cash</option>
                <option value="BANK">Bank Transfer</option>
                <option value="CHECK">Cheque</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Start Year</label>
              <input type="number" className="input-field mt-1" value={year} onChange={(e) => setYear(Number(e.target.value))} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Start Month</label>
              <input type="number" min={1} max={12} className="input-field mt-1" value={month} onChange={(e) => setMonth(Number(e.target.value))} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600"># Months</label>
              <input type="number" min={1} max={24} className="input-field mt-1" value={monthCount} onChange={(e) => setMonthCount(Number(e.target.value))} />
            </div>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Notes</label>
            <input className="input-field mt-1" value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
          <button
            className="btn-primary w-full"
            disabled={!householdId || recordPayment.isPending}
            onClick={() => recordPayment.mutate()}
          >
            {recordPayment.isPending ? "Recording..." : "Collect & Open 80mm Receipt"}
          </button>

          {hasRole(["SUPER_ADMIN", "TREASURER"]) && (
            <div className="mt-4 border-t border-slate-200 pt-4 space-y-2">
              <h3 className="text-xs font-semibold uppercase text-slate-500">Fee Tier Settings</h3>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  placeholder={`Fee (${settings?.standard_fee_lkr || 1000})`}
                  className="input-field text-xs"
                  value={newFee}
                  onChange={(e) => setNewFee(e.target.value)}
                />
                <input
                  type="number"
                  placeholder={`Thresh (${settings?.arrears_threshold_months || 3}m)`}
                  className="input-field text-xs"
                  value={newThreshold}
                  onChange={(e) => setNewThreshold(e.target.value)}
                />
              </div>
              <button className="btn-secondary w-full text-xs" onClick={() => updateTier.mutate()}>
                Update Fee Tier
              </button>
            </div>
          )}
        </div>

        {/* Payments History */}
        <div className="card overflow-hidden lg:col-span-2">
          <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">
            Recent Sandha Receipts
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Receipt</th>
                  <th className="px-4 py-2.5">Household</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Amount</th>
                  <th className="px-4 py-2.5">Date</th>
                  <th className="px-4 py-2.5">Print</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {payments?.results.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-2.5 font-mono text-xs font-semibold text-emerald-800">{p.receipt_no}</td>
                    <td className="px-4 py-2.5 text-xs">
                      <div className="font-medium text-slate-900">{p.head_name}</div>
                      <div className="text-slate-500">{p.household_code}</div>
                    </td>
                    <td className="px-4 py-2.5"><span className="badge bg-slate-100 text-slate-700">{p.payment_type}</span></td>
                    <td className="px-4 py-2.5 font-semibold">{formatLkr(p.total_amount)}</td>
                    <td className="px-4 py-2.5 text-xs text-slate-500">{p.payment_date}</td>
                    <td className="px-4 py-2.5">
                      <button className="btn-secondary px-2 py-1 text-xs" onClick={() => openReceipt(p.id)}>
                        <Printer className="h-3.5 w-3.5" /> 80mm
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Arrears Defaulters */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">
          Arrears Defaulters (&gt; {defaulters?.threshold_months || 3} months unpaid) — {defaulters?.defaulters.length || 0} households
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Household ID</th>
                <th className="px-4 py-2.5">Head Name</th>
                <th className="px-4 py-2.5">Phone</th>
                <th className="px-4 py-2.5">Lang</th>
                <th className="px-4 py-2.5">Months Due</th>
                <th className="px-4 py-2.5">Total Due</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {defaulters?.defaulters.map((d) => (
                <tr key={d.household_id}>
                  <td className="px-4 py-2.5 font-mono text-xs">{d.household_id}</td>
                  <td className="px-4 py-2.5 font-medium">{d.head_name}</td>
                  <td className="px-4 py-2.5 text-xs">{d.phone}</td>
                  <td className="px-4 py-2.5"><span className="badge bg-indigo-50 text-indigo-700">{d.preferred_language}</span></td>
                  <td className="px-4 py-2.5 font-semibold text-rose-700">{d.arrears_months}</td>
                  <td className="px-4 py-2.5 font-semibold">{formatLkr(d.total_due)}</td>
                </tr>
              ))}
              {(!defaulters || defaulters.defaulters.length === 0) && (
                <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-400">No households exceed the arrears threshold.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 80mm Thermal Receipt Modal */}
      {receipt && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="rounded-xl bg-white p-5 shadow-2xl">
            <div className="thermal-80mm mx-auto w-[302px] border border-dashed border-slate-400 p-4 font-mono text-xs text-slate-900">
              <div className="text-center border-b border-dashed border-slate-400 pb-2">
                <div className="text-sm font-bold">{receipt.mosque.name}</div>
                <div>{receipt.mosque.address}</div>
                <div>Tel: {receipt.mosque.phone}</div>
                <div className="mt-1 font-bold">SANDHA OFFICIAL RECEIPT</div>
              </div>
              <div className="mt-2 space-y-0.5 border-b border-dashed border-slate-400 pb-2">
                <div>Receipt: {receipt.receipt_no}</div>
                <div>Ledger:  {receipt.tx_no}</div>
                <div>Date:    {receipt.payment_date}</div>
                <div>HH ID:   {receipt.household_id}</div>
                <div>Name:    {receipt.head_name}</div>
                <div>Type:    {receipt.payment_type} ({receipt.payment_method})</div>
              </div>
              <div className="mt-2 border-b border-dashed border-slate-400 pb-2">
                <div className="font-bold mb-1">Periods Covered:</div>
                {receipt.months_covered.map((m, i) => (
                  <div key={i} className="flex justify-between">
                    <span>{m.year}-{String(m.month).padStart(2, "0")}</span>
                    <span>{Number(m.amount).toFixed(2)}</span>
                  </div>
                ))}
              </div>
              <div className="mt-2 flex justify-between text-sm font-bold">
                <span>TOTAL (LKR)</span>
                <span>{Number(receipt.total_amount).toFixed(2)}</span>
              </div>
              <div className="mt-3 text-center text-[10px] text-slate-600">
                <div>Collected by: {receipt.collected_by}</div>
                <div>Printed (Colombo): {receipt.printed_at_colombo}</div>
                <div className="mt-1">Jazakallah Khair!</div>
              </div>
            </div>
            <div className="no-print mt-4 flex justify-end gap-2">
              <button className="btn-secondary" onClick={() => setReceipt(null)}>
                <X className="h-4 w-4" /> Close
              </button>
              <button className="btn-primary" onClick={() => window.print()}>
                <Printer className="h-4 w-4" /> Print 80mm Receipt
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

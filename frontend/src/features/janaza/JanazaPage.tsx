import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { HeartHandshake, Radio, Plus } from "lucide-react";
import { api, formatLkr } from "../../lib/api";
import { JanazaRecord, Member, Paginated } from "../../types";

export const JanazaPage: React.FC = () => {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    member: "",
    date_of_death: new Date().toISOString().slice(0, 10),
    burial_ground: "Mahalla Burial Ground",
    burial_plot_no: "",
    prayer_location: "",
    cause_of_death: "",
    welfare_payout_amount: "0.00",
    welfare_fund_code: "SADAKAH",
    notes: "",
  });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const { data: livingMembers } = useQuery<Paginated<Member>>({
    queryKey: ["living-members"],
    queryFn: async () =>
      (await api.get("/households/members/", { params: { living_status: "ALIVE", page_size: 200 } })).data,
  });

  const { data: records } = useQuery<Paginated<JanazaRecord>>({
    queryKey: ["janaza-records"],
    queryFn: async () => (await api.get("/janaza/")).data,
  });

  const createJanaza = useMutation({
    mutationFn: async () =>
      (await api.post<JanazaRecord>("/janaza/", { ...form, member: Number(form.member) })).data,
    onSuccess: (rec) => {
      qc.invalidateQueries({ queryKey: ["janaza-records"] });
      qc.invalidateQueries({ queryKey: ["living-members"] });
      qc.invalidateQueries({ queryKey: ["households"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setMessage(`Recorded ${rec.case_no}. Member marked DECEASED & excluded from future Qurbani counts.`);
      setError("");
      setForm({ ...form, member: "", burial_plot_no: "", cause_of_death: "", welfare_payout_amount: "0.00", notes: "" });
    },
    onError: (err: any) => setError(err.response?.data?.detail || "Failed to log Janaza."),
  });

  const broadcast = useMutation({
    mutationFn: async (id: number) => (await api.post(`/janaza/${id}/broadcast-sms/`, {})).data,
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["janaza-records"] });
      setMessage(`One-click SMS broadcast queued: ${res.total_queued} messages (Batch ${res.batch_no}).`);
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Janaza Registry &amp; Broadcasts</h1>
        <p className="text-sm text-slate-500">
          Atomically marks member DECEASED, excludes from future Qurbani counts, logs burial plot &amp; welfare payout, and sends SMS broadcasts.
        </p>
      </div>

      {message && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">{message}</div>}
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">{error}</div>}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="card p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Plus className="h-4 w-4 text-emerald-700" /> Log Janaza Record
          </h2>
          <div>
            <label className="text-xs font-medium text-slate-600">Deceased Member *</label>
            <select className="input-field mt-1" value={form.member} onChange={(e) => setForm({ ...form, member: e.target.value })}>
              <option value="">Select living member...</option>
              {livingMembers?.results.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name} ({m.household_code})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Date of Death *</label>
              <input type="date" className="input-field mt-1" value={form.date_of_death} onChange={(e) => setForm({ ...form, date_of_death: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Plot Number</label>
              <input className="input-field mt-1" placeholder="e.g. B-14" value={form.burial_plot_no} onChange={(e) => setForm({ ...form, burial_plot_no: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Burial Ground</label>
            <input className="input-field mt-1" value={form.burial_ground} onChange={(e) => setForm({ ...form, burial_ground: e.target.value })} />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Prayer Location</label>
            <input className="input-field mt-1" value={form.prayer_location} onChange={(e) => setForm({ ...form, prayer_location: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Welfare Payout (LKR)</label>
              <input type="number" className="input-field mt-1" value={form.welfare_payout_amount} onChange={(e) => setForm({ ...form, welfare_payout_amount: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Source Fund</label>
              <select className="input-field mt-1" value={form.welfare_fund_code} onChange={(e) => setForm({ ...form, welfare_fund_code: e.target.value })}>
                <option value="SADAKAH">SADAKAH</option>
                <option value="ZAKAT">ZAKAT</option>
                <option value="JUMMA_TILL">JUMMA_TILL</option>
                <option value="SANDHA">SANDHA</option>
              </select>
            </div>
          </div>
          <button
            className="btn-primary w-full"
            disabled={!form.member || createJanaza.isPending}
            onClick={() => createJanaza.mutate()}
          >
            <HeartHandshake className="h-4 w-4" /> Record Janaza
          </button>
        </div>

        <div className="card overflow-hidden lg:col-span-2">
          <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">
            Janaza Cases &amp; SMS Delivery Audit
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Case</th>
                  <th className="px-4 py-2.5">Member</th>
                  <th className="px-4 py-2.5">Burial / Plot</th>
                  <th className="px-4 py-2.5">Welfare</th>
                  <th className="px-4 py-2.5">Broadcast</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records?.results.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2.5 font-mono text-xs font-semibold">{r.case_no}</td>
                    <td className="px-4 py-2.5 text-xs">
                      <div className="font-medium text-slate-900">{r.member_name}</div>
                      <div className="text-slate-500">{r.household_code} · {r.date_of_death}</div>
                    </td>
                    <td className="px-4 py-2.5 text-xs text-slate-600">
                      {r.burial_ground} ({r.burial_plot_no || "TBD"})
                    </td>
                    <td className="px-4 py-2.5 text-xs font-semibold">
                      {formatLkr(r.welfare_payout_amount)}
                      <div className="font-normal text-slate-500">{r.welfare_fund_code}</div>
                    </td>
                    <td className="px-4 py-2.5">
                      {r.sms_batch_no ? (
                        <div className="text-[11px] text-emerald-700">
                          <div className="font-mono font-semibold">{r.sms_batch_no}</div>
                          <div>Sent {r.sms_sent}/{r.sms_total}</div>
                        </div>
                      ) : (
                        <button className="btn-secondary px-2 py-1 text-xs" onClick={() => broadcast.mutate(r.id)}>
                          <Radio className="h-3.5 w-3.5" /> Broadcast SMS
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {records?.results.length === 0 && (
                  <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-400">No Janaza records logged yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

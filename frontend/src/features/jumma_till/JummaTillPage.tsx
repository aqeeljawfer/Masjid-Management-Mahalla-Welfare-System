import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Coins, CheckSquare } from "lucide-react";
import { api, formatLkr } from "../../lib/api";
import { JummaTillCount, Paginated } from "../../types";

const NOTE_DENOMS = [5000, 1000, 500, 100, 50, 20];
const COIN_DENOMS = [20, 10, 5, 2, 1];

export const JummaTillPage: React.FC = () => {
  const qc = useQueryClient();
  const [collectionDate, setCollectionDate] = useState(new Date().toISOString().slice(0, 10));
  const [noteCounts, setNoteCounts] = useState<Record<string, number>>({});
  const [coinCounts, setCoinCounts] = useState<Record<string, number>>({});
  const [counterName, setCounterName] = useState("");
  const [verifierName, setVerifierName] = useState("");
  const [notes, setNotes] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const notesTotal = useMemo(
    () => NOTE_DENOMS.reduce((acc, d) => acc + d * (noteCounts[String(d)] || 0), 0),
    [noteCounts]
  );
  const coinsTotal = useMemo(
    () => COIN_DENOMS.reduce((acc, d) => acc + d * (coinCounts[String(d)] || 0), 0),
    [coinCounts]
  );
  const grandTotal = notesTotal + coinsTotal;

  const { data: counts } = useQuery<Paginated<JummaTillCount>>({
    queryKey: ["jumma-till"],
    queryFn: async () => (await api.get("/jumma-till/")).data,
  });

  const submit = useMutation({
    mutationFn: async () =>
      (
        await api.post<JummaTillCount>("/jumma-till/", {
          collection_date: collectionDate,
          note_counts: noteCounts,
          coin_counts: coinCounts,
          counter_name: counterName,
          verifier_name: verifierName,
          notes,
        })
      ).data,
    onSuccess: (created) => {
      qc.invalidateQueries({ queryKey: ["jumma-till"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      setMsg(`Recorded ${created.count_no} — ${formatLkr(created.grand_total)} posted to JUMMA_TILL fund.`);
      setError("");
      setNoteCounts({});
      setCoinCounts({});
      setCounterName("");
      setVerifierName("");
      setNotes("");
    },
    onError: (err: any) => setError(err.response?.data?.detail || "Failed to submit Jumma Till count."),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Jumma Till Dual-Signoff Cash Count</h1>
        <p className="text-sm text-slate-500">
          LKR note &amp; coin breakdown requiring two separate signatures (Counter Name &amp; Verifier Name).
        </p>
      </div>

      {msg && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">{msg}</div>}
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">{error}</div>}

      <div className="card p-5 space-y-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label className="text-xs font-medium text-slate-600">Collection Date *</label>
            <input type="date" className="input-field mt-1" value={collectionDate} onChange={(e) => setCollectionDate(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Counter Name *</label>
            <input className="input-field mt-1" placeholder="Person counting cash" value={counterName} onChange={(e) => setCounterName(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Verifier Name *</label>
            <input className="input-field mt-1" placeholder="Independent verifier" value={verifierName} onChange={(e) => setVerifierName(e.target.value)} />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div>
            <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-emerald-800">LKR Notes</h3>
            <div className="space-y-2">
              {NOTE_DENOMS.map((d) => {
                const qty = noteCounts[String(d)] || 0;
                return (
                  <div key={d} className="grid grid-cols-3 items-center gap-2 text-sm">
                    <span className="font-mono font-semibold text-slate-700">Rs. {d.toLocaleString()}</span>
                    <input
                      type="number"
                      min={0}
                      className="input-field py-1.5 text-right"
                      value={qty || ""}
                      placeholder="0"
                      onChange={(e) => setNoteCounts({ ...noteCounts, [String(d)]: Math.max(0, Number(e.target.value) || 0) })}
                    />
                    <span className="text-right font-mono text-xs text-slate-600">{(d * qty).toLocaleString()}</span>
                  </div>
                );
              })}
              <div className="flex justify-between border-t border-slate-200 pt-2 text-sm font-bold">
                <span>Notes Subtotal</span>
                <span>{formatLkr(notesTotal)}</span>
              </div>
            </div>
          </div>

          <div>
            <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-emerald-800">LKR Coins</h3>
            <div className="space-y-2">
              {COIN_DENOMS.map((d) => {
                const qty = coinCounts[String(d)] || 0;
                return (
                  <div key={d} className="grid grid-cols-3 items-center gap-2 text-sm">
                    <span className="font-mono font-semibold text-slate-700">Rs. {d}</span>
                    <input
                      type="number"
                      min={0}
                      className="input-field py-1.5 text-right"
                      value={qty || ""}
                      placeholder="0"
                      onChange={(e) => setCoinCounts({ ...coinCounts, [String(d)]: Math.max(0, Number(e.target.value) || 0) })}
                    />
                    <span className="text-right font-mono text-xs text-slate-600">{(d * qty).toLocaleString()}</span>
                  </div>
                );
              })}
              <div className="flex justify-between border-t border-slate-200 pt-2 text-sm font-bold">
                <span>Coins Subtotal</span>
                <span>{formatLkr(coinsTotal)}</span>
              </div>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl bg-emerald-50 p-4">
          <div className="flex items-center gap-3">
            <Coins className="h-6 w-6 text-emerald-700" />
            <div>
              <div className="text-xs font-medium text-emerald-800">Grand Total (LKR)</div>
              <div className="text-2xl font-bold text-emerald-950">{formatLkr(grandTotal)}</div>
            </div>
          </div>
          <button
            className="btn-primary"
            disabled={grandTotal <= 0 || !counterName.trim() || !verifierName.trim() || submit.isPending}
            onClick={() => submit.mutate()}
          >
            <CheckSquare className="h-4 w-4" /> Submit Dual-Signoff Count
          </button>
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">
          Verified Jumma Till History
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Count #</th>
                <th className="px-4 py-2.5">Date</th>
                <th className="px-4 py-2.5">Notes</th>
                <th className="px-4 py-2.5">Coins</th>
                <th className="px-4 py-2.5">Grand Total</th>
                <th className="px-4 py-2.5">Dual Signoff</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {counts?.results.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-2.5 font-mono text-xs font-semibold text-emerald-800">{c.count_no}</td>
                  <td className="px-4 py-2.5 text-xs">{c.collection_date}</td>
                  <td className="px-4 py-2.5 text-xs">{formatLkr(c.notes_total)}</td>
                  <td className="px-4 py-2.5 text-xs">{formatLkr(c.coins_total)}</td>
                  <td className="px-4 py-2.5 font-bold">{formatLkr(c.grand_total)}</td>
                  <td className="px-4 py-2.5 text-xs text-slate-600">
                    {c.counter_name} / {c.verifier_name}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

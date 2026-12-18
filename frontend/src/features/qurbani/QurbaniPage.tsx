import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Html5QrcodeScanner } from "html5-qrcode";
import { CheckCircle2, Lock, Plus, QrCode, AlertTriangle } from "lucide-react";
import { api } from "../../lib/api";
import { Paginated, QurbaniCampaign } from "../../types";
import { useAuth } from "../auth/AuthContext";

interface PreviewData {
  campaign_id: number;
  eligible_households: number;
  tier_breakdown: { "1_to_3": number; "4_to_6": number; "7_plus": number; zakat_bonus_households: number };
  available_stock_kg: string;
  total_required_kg: string;
  surplus_or_deficit_kg: string;
  has_sufficient_stock: boolean;
}

export const QurbaniPage: React.FC = () => {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const [selectedCampaignId, setSelectedCampaignId] = useState<number | null>(null);
  const [campForm, setCampForm] = useState({ name: "", year: new Date().getFullYear(), total_meat_stock_kg: "0.00" });
  const [donorForm, setDonorForm] = useState({
    tag_number: "",
    donor_name: "",
    animal_type: "COW",
    share_type: "HISSA",
    estimated_meat_kg: "20.00",
    contribution_amount: "30000.00",
  });
  const [manualQr, setManualQr] = useState("");
  const [scannerOn, setScannerOn] = useState(false);
  const [claimResult, setClaimResult] = useState<{ ok: boolean; text: string } | null>(null);
  const scannerRef = useRef<Html5QrcodeScanner | null>(null);

  const { data: campaigns } = useQuery<Paginated<QurbaniCampaign>>({
    queryKey: ["qurbani-campaigns"],
    queryFn: async () => (await api.get("/qurbani/campaigns/")).data,
  });

  const activeCampaign = campaigns?.results.find((c) => c.id === selectedCampaignId) || campaigns?.results[0] || null;

  const { data: preview } = useQuery<PreviewData>({
    queryKey: ["qurbani-preview", activeCampaign?.id],
    queryFn: async () => (await api.get(`/qurbani/campaigns/${activeCampaign!.id}/reconciliation-preview/`)).data,
    enabled: Boolean(activeCampaign),
  });

  const createCampaign = useMutation({
    mutationFn: async () => (await api.post("/qurbani/campaigns/", campForm)).data,
    onSuccess: (created) => {
      qc.invalidateQueries({ queryKey: ["qurbani-campaigns"] });
      setSelectedCampaignId(created.id);
      setCampForm({ name: "", year: new Date().getFullYear(), total_meat_stock_kg: "0.00" });
    },
  });

  const addDonor = useMutation({
    mutationFn: async () =>
      (await api.post("/qurbani/donors/", { ...donorForm, campaign: activeCampaign!.id })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["qurbani-preview", activeCampaign?.id] });
      qc.invalidateQueries({ queryKey: ["qurbani-campaigns"] });
      setDonorForm({ ...donorForm, tag_number: "", donor_name: "" });
    },
  });

  const lockCampaign = useMutation({
    mutationFn: async () =>
      (await api.post(`/qurbani/campaigns/${activeCampaign!.id}/lock/`, { allow_deficit: true })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["qurbani-campaigns"] });
      qc.invalidateQueries({ queryKey: ["qurbani-preview", activeCampaign?.id] });
    },
  });

  const submitClaim = async (qrPayload: string) => {
    if (!activeCampaign) return;
    try {
      const resp = await api.post(`/qurbani/campaigns/${activeCampaign.id}/claim/`, {
        qr_payload: qrPayload,
      });
      setClaimResult({ ok: true, text: resp.data.message });
      qc.invalidateQueries({ queryKey: ["qurbani-campaigns"] });
    } catch (err: any) {
      const data = err.response?.data;
      setClaimResult({
        ok: false,
        text: data?.message || data?.detail || "Claim rejected.",
      });
    }
  };

  useEffect(() => {
    if (!scannerOn || !activeCampaign) return;
    const scanner = new Html5QrcodeScanner("mmws-qr-reader", { fps: 10, qrbox: 220 }, false);
    scanner.render(
      (decodedText) => {
        submitClaim(decodedText);
        scanner.pause(true);
        setTimeout(() => scanner.resume(), 1800);
      },
      () => {}
    );
    scannerRef.current = scanner;
    return () => {
      scanner.clear().catch(() => {});
      scannerRef.current = null;
    };
  }, [scannerOn, activeCampaign?.id]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Qurbani Campaign &amp; QR Distribution</h1>
        <p className="text-sm text-slate-500">
          Allocation tiers: 1–3 members = 1.0 kg · 4–6 = 1.5 kg · 7+ = 2.0 kg · Zakat-eligible bonus = +0.5 kg.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="card p-5 space-y-4">
          <h2 className="text-sm font-bold text-slate-900">Campaigns</h2>
          <div className="space-y-2">
            {campaigns?.results.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelectedCampaignId(c.id)}
                className={`w-full rounded-lg border p-3 text-left text-xs transition ${
                  activeCampaign?.id === c.id ? "border-emerald-600 bg-emerald-50" : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-900">{c.name}</span>
                  <span className="badge bg-slate-100 text-slate-700">{c.status}</span>
                </div>
                <div className="mt-1 text-slate-500">
                  Donors: {c.donor_count} · Claimed: {c.claimed_count}/{c.allocation_count}
                </div>
              </button>
            ))}
          </div>

          {hasRole(["SUPER_ADMIN"]) && (
            <div className="border-t border-slate-200 pt-3 space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-500">New Campaign</div>
              <input className="input-field text-xs" placeholder="Campaign Name" value={campForm.name} onChange={(e) => setCampForm({ ...campForm, name: e.target.value })} />
              <div className="grid grid-cols-2 gap-2">
                <input type="number" className="input-field text-xs" value={campForm.year} onChange={(e) => setCampForm({ ...campForm, year: Number(e.target.value) })} />
                <input type="number" className="input-field text-xs" placeholder="Stock kg" value={campForm.total_meat_stock_kg} onChange={(e) => setCampForm({ ...campForm, total_meat_stock_kg: e.target.value })} />
              </div>
              <button className="btn-primary w-full text-xs" disabled={!campForm.name} onClick={() => createCampaign.mutate()}>
                <Plus className="h-3.5 w-3.5" /> Create Campaign
              </button>
            </div>
          )}
        </div>

        <div className="space-y-5 lg:col-span-2">
          {activeCampaign && preview && (
            <div className="card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-slate-900">{activeCampaign.name} — Stock Reconciliation</h2>
                  <p className="text-xs text-slate-500">
                    Eligible HH: {preview.eligible_households} · 1–3: {preview.tier_breakdown["1_to_3"]} · 4–6: {preview.tier_breakdown["4_to_6"]} · 7+: {preview.tier_breakdown["7_plus"]} · Zakat Bonus: {preview.tier_breakdown.zakat_bonus_households}
                  </p>
                </div>
                {hasRole(["SUPER_ADMIN"]) && activeCampaign.status === "DRAFT" && (
                  <button className="btn-primary text-xs" onClick={() => lockCampaign.mutate()}>
                    <Lock className="h-3.5 w-3.5" /> Lock Allocations
                  </button>
                )}
              </div>

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-[11px] text-slate-500">Available Stock</div>
                  <div className="text-lg font-bold text-slate-900">{preview.available_stock_kg} kg</div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-[11px] text-slate-500">Required Stock</div>
                  <div className="text-lg font-bold text-slate-900">{preview.total_required_kg} kg</div>
                </div>
                <div className={`rounded-lg p-3 ${preview.has_sufficient_stock ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"}`}>
                  <div className="text-[11px]">Surplus / Deficit</div>
                  <div className="text-lg font-bold">{preview.surplus_or_deficit_kg} kg</div>
                </div>
              </div>

              {/* Donor Registration */}
              <div className="border-t border-slate-200 pt-4">
                <div className="mb-2 text-xs font-semibold uppercase text-slate-500">Register Animal / Hissa Donor</div>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  <input className="input-field text-xs" placeholder="Tag # (COW-01)" value={donorForm.tag_number} onChange={(e) => setDonorForm({ ...donorForm, tag_number: e.target.value })} />
                  <input className="input-field text-xs" placeholder="Donor Name" value={donorForm.donor_name} onChange={(e) => setDonorForm({ ...donorForm, donor_name: e.target.value })} />
                  <select className="input-field text-xs" value={donorForm.share_type} onChange={(e) => setDonorForm({ ...donorForm, share_type: e.target.value })}>
                    <option value="HISSA">Hissa (1/7)</option>
                    <option value="FULL_ANIMAL">Full Animal</option>
                  </select>
                  <input type="number" className="input-field text-xs" placeholder="Est kg" value={donorForm.estimated_meat_kg} onChange={(e) => setDonorForm({ ...donorForm, estimated_meat_kg: e.target.value })} />
                  <button className="btn-secondary text-xs" disabled={!donorForm.tag_number || !donorForm.donor_name} onClick={() => addDonor.mutate()}>
                    Add Donor
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* QR Distribution Verifier */}
          {activeCampaign && (
            <div className="card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
                  <QrCode className="h-5 w-5 text-emerald-700" /> Parcel Claim Verification (Atomic &amp; Idempotent)
                </h2>
                <button className="btn-secondary text-xs" onClick={() => setScannerOn((v) => !v)}>
                  {scannerOn ? "Stop Camera Scanner" : "Start Mobile QR Camera"}
                </button>
              </div>

              {scannerOn && <div id="mmws-qr-reader" className="mx-auto max-w-sm overflow-hidden rounded-lg border border-slate-200" />}

              <div className="flex gap-2">
                <input
                  className="input-field font-mono"
                  placeholder="Scan or enter QR payload (e.g. MMWS:HH:MSJ-0001)"
                  value={manualQr}
                  onChange={(e) => setManualQr(e.target.value)}
                />
                <button
                  className="btn-primary shrink-0"
                  disabled={!manualQr.trim()}
                  onClick={() => {
                    submitClaim(manualQr.trim());
                    setManualQr("");
                  }}
                >
                  Verify &amp; Claim
                </button>
              </div>

              {claimResult && (
                <div
                  className={`flex items-center gap-2 rounded-lg border p-3 text-sm font-medium ${
                    claimResult.ok
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : "border-amber-300 bg-amber-50 text-amber-900"
                  }`}
                >
                  {claimResult.ok ? <CheckCircle2 className="h-5 w-5 shrink-0" /> : <AlertTriangle className="h-5 w-5 shrink-0" />}
                  {claimResult.text}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

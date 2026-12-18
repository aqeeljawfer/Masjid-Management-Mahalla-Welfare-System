import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Printer, QrCode, Search, ShieldCheck, UserPlus, X } from "lucide-react";
import { api, formatLkr } from "../../lib/api";
import { Household, Paginated } from "../../types";
import { useAuth } from "../auth/AuthContext";

interface IdCardData {
  mosque: { name: string; address: string; phone: string; reg_no: string };
  household_id: string;
  head_name: string;
  address: string;
  street_zone: string;
  phone: string;
  zakat_eligible: boolean;
  sandha_status: string;
  living_member_count: number;
  qr_payload: string;
  qr_data_uri: string;
}

export const HouseholdsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [showMemberModal, setShowMemberModal] = useState(false);
  const [idCard, setIdCard] = useState<IdCardData | null>(null);
  const [formError, setFormError] = useState("");

  const [hhForm, setHhForm] = useState({
    head_name: "",
    address: "",
    street_zone: "",
    phone: "",
    preferred_language: "EN",
    sandha_status: "STANDARD",
    custom_sandha_fee: "",
  });

  const [memberForm, setMemberForm] = useState({
    full_name: "",
    nic: "",
    gender: "MALE",
    relationship: "DEPENDENT",
    blood_group: "UNKNOWN",
    phone: "",
    occupation: "",
  });

  const { data: listData, isLoading } = useQuery<Paginated<Household>>({
    queryKey: ["households", search],
    queryFn: async () =>
      (await api.get("/households/", { params: search ? { search } : {} })).data,
  });

  const { data: detail } = useQuery<Household>({
    queryKey: ["household", selectedId],
    queryFn: async () => (await api.get(`/households/${selectedId}/`)).data,
    enabled: Boolean(selectedId),
  });

  const createHousehold = useMutation({
    mutationFn: async () => {
      const payload: Record<string, unknown> = { ...hhForm };
      if (payload.sandha_status !== "CUSTOM") delete payload.custom_sandha_fee;
      return (await api.post("/households/", payload)).data;
    },
    onSuccess: (created) => {
      qc.invalidateQueries({ queryKey: ["households"] });
      setShowCreate(false);
      setSelectedId(created.id);
      setHhForm({
        head_name: "",
        address: "",
        street_zone: "",
        phone: "",
        preferred_language: "EN",
        sandha_status: "STANDARD",
        custom_sandha_fee: "",
      });
      setFormError("");
    },
    onError: (err: any) => setFormError(err.response?.data?.detail || "Failed to create household."),
  });

  const addMember = useMutation({
    mutationFn: async () =>
      (await api.post("/households/members/", { ...memberForm, household: selectedId })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["household", selectedId] });
      qc.invalidateQueries({ queryKey: ["households"] });
      setShowMemberModal(false);
      setMemberForm({
        full_name: "",
        nic: "",
        gender: "MALE",
        relationship: "DEPENDENT",
        blood_group: "UNKNOWN",
        phone: "",
        occupation: "",
      });
      setFormError("");
    },
    onError: (err: any) => {
      const d = err.response?.data;
      setFormError(d?.nic?.[0] || d?.detail || "Failed to add member. Check NIC format.");
    },
  });

  const toggleZakat = useMutation({
    mutationFn: async ({ id, eligible }: { id: number; eligible: boolean }) =>
      (await api.post(`/households/${id}/approve-zakat/`, { eligible })).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["household", selectedId] });
      qc.invalidateQueries({ queryKey: ["households"] });
    },
  });

  const openIdCard = async (id: number) => {
    const res = await api.get<IdCardData>(`/households/${id}/id-card/`);
    setIdCard(res.data);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Households &amp; Members</h1>
          <p className="text-sm text-slate-500">Sequential IDs (MSJ-0001), NIC validation &amp; QR membership ID cards.</p>
        </div>
        <button className="btn-primary" onClick={() => { setFormError(""); setShowCreate(true); }}>
          <Plus className="h-4 w-4" /> Register Household
        </button>
      </div>

      <div className="relative max-w-md">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input
          className="input-field pl-9"
          placeholder="Search ID, Head Name, Phone, NIC, or Zone..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="card overflow-hidden lg:col-span-2">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Head of Household</th>
                  <th className="px-4 py-3">Zone / Phone</th>
                  <th className="px-4 py-3">Living</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {isLoading && (
                  <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">Loading...</td></tr>
                )}
                {listData?.results.map((hh) => (
                  <tr
                    key={hh.id}
                    onClick={() => setSelectedId(hh.id)}
                    className={`cursor-pointer hover:bg-emerald-50/50 ${selectedId === hh.id ? "bg-emerald-50" : ""}`}
                  >
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-emerald-800">{hh.household_id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{hh.head_name}</div>
                      <div className="text-xs text-slate-500">Lang: {hh.preferred_language}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <div>{hh.street_zone}</div>
                      <div>{hh.phone}</div>
                    </td>
                    <td className="px-4 py-3 font-semibold">{hh.living_member_count}</td>
                    <td className="px-4 py-3 space-x-1">
                      {hh.zakat_eligible && <span className="badge bg-amber-100 text-amber-800">Zakat</span>}
                      <span className="badge bg-slate-100 text-slate-700">{hh.sandha_status}</span>
                    </td>
                  </tr>
                ))}
                {!isLoading && listData?.results.length === 0 && (
                  <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-400">No households found.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Household Details */}
        <div className="card p-5">
          {!detail ? (
            <div className="py-12 text-center text-sm text-slate-400">
              Select a household to inspect members, print QR ID card, or approve Zakat eligibility.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-mono text-xs font-semibold text-emerald-700">{detail.household_id}</div>
                  <h2 className="text-lg font-bold text-slate-900">{detail.head_name}</h2>
                  <p className="text-xs text-slate-500">{detail.address}</p>
                  <p className="mt-1 text-xs text-slate-600">
                    {detail.street_zone} · {detail.phone} · Monthly Fee: {formatLkr(detail.effective_monthly_fee)}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <button className="btn-secondary text-xs" onClick={() => openIdCard(detail.id)}>
                  <QrCode className="h-3.5 w-3.5" /> QR ID Card
                </button>
                <button className="btn-primary text-xs" onClick={() => { setFormError(""); setShowMemberModal(true); }}>
                  <UserPlus className="h-3.5 w-3.5" /> Add Member
                </button>
                {hasRole(["SUPER_ADMIN"]) && (
                  <button
                    className="btn-secondary text-xs"
                    onClick={() => toggleZakat.mutate({ id: detail.id, eligible: !detail.zakat_eligible })}
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {detail.zakat_eligible ? "Revoke Zakat" : "Approve Zakat"}
                  </button>
                )}
              </div>

              <div className="border-t border-slate-200 pt-3">
                <h3 className="mb-2 text-xs font-semibold uppercase text-slate-500">
                  Members ({detail.members?.length || 0})
                </h3>
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {detail.members?.map((m) => (
                    <div key={m.id} className="rounded-lg border border-slate-200 p-2.5 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900">{m.full_name}</span>
                        <span
                          className={`badge ${
                            m.living_status === "ALIVE"
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-slate-200 text-slate-700"
                          }`}
                        >
                          {m.living_status}
                        </span>
                      </div>
                      <div className="mt-1 text-slate-500">
                        {m.relationship} · NIC: {m.nic || "—"} · Blood: {m.blood_group}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Create Household Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold">Register New Household</h3>
              <button onClick={() => setShowCreate(false)}><X className="h-5 w-5 text-slate-400" /></button>
            </div>
            {formError && <div className="mb-3 rounded-lg bg-rose-50 p-2 text-xs text-rose-700">{formError}</div>}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-slate-600">Head of Household *</label>
                <input className="input-field mt-1" value={hhForm.head_name} onChange={(e) => setHhForm({ ...hhForm, head_name: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-slate-600">Address *</label>
                <input className="input-field mt-1" value={hhForm.address} onChange={(e) => setHhForm({ ...hhForm, address: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Street / Zone *</label>
                <input className="input-field mt-1" value={hhForm.street_zone} onChange={(e) => setHhForm({ ...hhForm, street_zone: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Phone *</label>
                <input className="input-field mt-1" value={hhForm.phone} onChange={(e) => setHhForm({ ...hhForm, phone: e.target.value })} placeholder="0771234567" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Preferred Language</label>
                <select className="input-field mt-1" value={hhForm.preferred_language} onChange={(e) => setHhForm({ ...hhForm, preferred_language: e.target.value })}>
                  <option value="EN">English (EN)</option>
                  <option value="SI">Sinhala (SI)</option>
                  <option value="TA">Tamil (TA)</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Sandha Tier</label>
                <select className="input-field mt-1" value={hhForm.sandha_status} onChange={(e) => setHhForm({ ...hhForm, sandha_status: e.target.value })}>
                  <option value="STANDARD">Standard Fee</option>
                  <option value="CUSTOM">Custom Donor Fee</option>
                  <option value="EXEMPT">Exempt</option>
                </select>
              </div>
              {hhForm.sandha_status === "CUSTOM" && (
                <div className="sm:col-span-2">
                  <label className="text-xs font-medium text-slate-600">Custom Monthly Fee (LKR)</label>
                  <input type="number" className="input-field mt-1" value={hhForm.custom_sandha_fee} onChange={(e) => setHhForm({ ...hhForm, custom_sandha_fee: e.target.value })} />
                </div>
              )}
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
              <button className="btn-primary" disabled={createHousehold.isPending} onClick={() => createHousehold.mutate()}>
                {createHousehold.isPending ? "Saving..." : "Save Household"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Add Member Modal */}
      {showMemberModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold">Add Member to {detail?.household_id}</h3>
              <button onClick={() => setShowMemberModal(false)}><X className="h-5 w-5 text-slate-400" /></button>
            </div>
            {formError && <div className="mb-3 rounded-lg bg-rose-50 p-2 text-xs text-rose-700">{formError}</div>}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-slate-600">Full Name *</label>
                <input className="input-field mt-1" value={memberForm.full_name} onChange={(e) => setMemberForm({ ...memberForm, full_name: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">NIC (auto-normalized)</label>
                <input className="input-field mt-1" placeholder="881234567V or 199012345678" value={memberForm.nic} onChange={(e) => setMemberForm({ ...memberForm, nic: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Blood Group</label>
                <select className="input-field mt-1" value={memberForm.blood_group} onChange={(e) => setMemberForm({ ...memberForm, blood_group: e.target.value })}>
                  {["UNKNOWN", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((bg) => (
                    <option key={bg} value={bg}>{bg}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Relationship</label>
                <select className="input-field mt-1" value={memberForm.relationship} onChange={(e) => setMemberForm({ ...memberForm, relationship: e.target.value })}>
                  {["HEAD", "SPOUSE", "SON", "DAUGHTER", "PARENT", "SIBLING", "DEPENDENT", "OTHER"].map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Gender</label>
                <select className="input-field mt-1" value={memberForm.gender} onChange={(e) => setMemberForm({ ...memberForm, gender: e.target.value })}>
                  <option value="MALE">Male</option>
                  <option value="FEMALE">Female</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-slate-600">Phone</label>
                <input className="input-field mt-1" value={memberForm.phone} onChange={(e) => setMemberForm({ ...memberForm, phone: e.target.value })} />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button className="btn-secondary" onClick={() => setShowMemberModal(false)}>Cancel</button>
              <button className="btn-primary" disabled={addMember.isPending} onClick={() => addMember.mutate()}>
                Add Member
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Printable QR ID Card Modal */}
      {idCard && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-2xl">
            <div className="id-card-print rounded-xl border-2 border-emerald-800 p-5">
              <div className="border-b border-emerald-700 pb-2 text-center">
                <div className="text-base font-bold uppercase text-emerald-900">{idCard.mosque.name}</div>
                <div className="text-[11px] text-slate-600">{idCard.mosque.address}</div>
                <div className="mt-1 text-[10px] font-semibold uppercase tracking-widest text-emerald-700">
                  Mahalla Membership ID Card
                </div>
              </div>
              <div className="mt-4 flex items-center gap-4">
                <img src={idCard.qr_data_uri} alt="Household QR" className="h-28 w-28 rounded border border-slate-200 p-1" />
                <div className="space-y-1 text-xs">
                  <div className="font-mono text-sm font-bold text-emerald-800">{idCard.household_id}</div>
                  <div className="font-semibold text-slate-900">{idCard.head_name}</div>
                  <div className="text-slate-600">{idCard.street_zone}</div>
                  <div className="text-slate-600">Tel: {idCard.phone}</div>
                  <div className="text-slate-600">Members: {idCard.living_member_count}</div>
                </div>
              </div>
              <div className="mt-3 text-center font-mono text-[10px] text-slate-400">{idCard.qr_payload}</div>
            </div>
            <div className="no-print mt-4 flex justify-end gap-2">
              <button className="btn-secondary" onClick={() => setIdCard(null)}>Close</button>
              <button className="btn-primary" onClick={() => window.print()}>
                <Printer className="h-4 w-4" /> Print ID Card
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

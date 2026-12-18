import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileDown, FileText, SearchCheck } from "lucide-react";
import { api, downloadProtectedFile } from "../../lib/api";
import { Certificate, Member, Paginated } from "../../types";

export const CertificatesPage: React.FC = () => {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    certificate_type: "NIKAH_CLEARANCE",
    member: "",
    purpose: "",
    remarks: "",
  });
  const [verifyNo, setVerifyNo] = useState("");
  const [verifyResult, setVerifyResult] = useState<string>("");

  const { data: members } = useQuery<Paginated<Member>>({
    queryKey: ["cert-members"],
    queryFn: async () => (await api.get("/households/members/", { params: { page_size: 200 } })).data,
  });

  const { data: certs } = useQuery<Paginated<Certificate>>({
    queryKey: ["certificates"],
    queryFn: async () => (await api.get("/households/certificates/")).data,
  });

  const issue = useMutation({
    mutationFn: async () =>
      (await api.post<Certificate>("/households/certificates/", { ...form, member: Number(form.member) })).data,
    onSuccess: (c) => {
      qc.invalidateQueries({ queryKey: ["certificates"] });
      setForm({ ...form, member: "", purpose: "", remarks: "" });
      downloadProtectedFile(`/households/certificates/${c.id}/pdf/`, `${c.certificate_no}.pdf`);
    },
  });

  const verifyCertificate = async () => {
    try {
      const resp = await api.get(`/households/certificates/verify/${verifyNo.trim()}/`);
      setVerifyResult(
        `VALID: ${resp.data.certificate_type} for ${resp.data.member_name} (${resp.data.household_id}), issued ${resp.data.issued_date}.`
      );
    } catch {
      setVerifyResult("INVALID: Certificate number not found.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Official Letterhead Certificates</h1>
        <p className="text-sm text-slate-500">
          Generate Nikah Clearance, No Objection, Residence &amp; Character PDFs with QR authenticity verification.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="card p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <FileText className="h-4 w-4 text-emerald-700" /> Issue New Certificate
          </h2>
          <div>
            <label className="text-xs font-medium text-slate-600">Certificate Type</label>
            <select className="input-field mt-1" value={form.certificate_type} onChange={(e) => setForm({ ...form, certificate_type: e.target.value })}>
              <option value="NIKAH_CLEARANCE">Nikah Clearance Certificate</option>
              <option value="NO_OBJECTION">No Objection Certificate (NOC)</option>
              <option value="RESIDENCE">Residence Verification Certificate</option>
              <option value="CHARACTER">Character Certificate</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-slate-600">Member *</label>
            <select className="input-field mt-1" value={form.member} onChange={(e) => setForm({ ...form, member: e.target.value })}>
              <option value="">Select member...</option>
              {members?.results.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name} ({m.household_code}) {m.nic ? `· ${m.nic}` : ""}
                </option>
              ))}
            </select>
          </div>
          <input className="input-field" placeholder="Purpose (e.g. Marriage registration)" value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} />
          <textarea className="input-field" rows={2} placeholder="Remarks (optional)" value={form.remarks} onChange={(e) => setForm({ ...form, remarks: e.target.value })} />
          <button className="btn-primary w-full" disabled={!form.member || issue.isPending} onClick={() => issue.mutate()}>
            Issue &amp; Download PDF
          </button>

          <div className="border-t border-slate-200 pt-4 space-y-2">
            <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase text-slate-500">
              <SearchCheck className="h-3.5 w-3.5" /> Verify Certificate No
            </h3>
            <div className="flex gap-2">
              <input className="input-field text-xs font-mono" placeholder="MMWS-NK-2026-0001" value={verifyNo} onChange={(e) => setVerifyNo(e.target.value)} />
              <button className="btn-secondary text-xs shrink-0" onClick={verifyCertificate}>Verify</button>
            </div>
            {verifyResult && <div className="rounded bg-slate-100 p-2 text-xs text-slate-700">{verifyResult}</div>}
          </div>
        </div>

        <div className="card overflow-hidden lg:col-span-2">
          <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">
            Issued Certificates Log
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Ref No</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Member</th>
                  <th className="px-4 py-2.5">Issued</th>
                  <th className="px-4 py-2.5">PDF</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {certs?.results.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold text-emerald-800">{c.certificate_no}</td>
                    <td className="px-4 py-2.5">{c.certificate_type_display}</td>
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-slate-900">{c.member_name}</div>
                      <div className="text-slate-500">{c.household_code}</div>
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{c.issued_date}</td>
                    <td className="px-4 py-2.5">
                      <button
                        className="btn-secondary px-2 py-1 text-[11px]"
                        onClick={() => downloadProtectedFile(`/households/certificates/${c.id}/pdf/`, `${c.certificate_no}.pdf`)}
                      >
                        <FileDown className="h-3.5 w-3.5" /> PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

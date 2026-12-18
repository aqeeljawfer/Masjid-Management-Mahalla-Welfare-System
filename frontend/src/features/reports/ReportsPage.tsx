import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { DatabaseBackup, Download, Shield, UserPlus } from "lucide-react";
import { api, downloadProtectedFile } from "../../lib/api";
import { AuditLog, Paginated, User } from "../../types";
import { useAuth } from "../auth/AuthContext";

export const ReportsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const isAdmin = hasRole(["SUPER_ADMIN"]);
  const isTreasurerOrAdmin = hasRole(["SUPER_ADMIN", "TREASURER"]);

  const [msg, setMsg] = useState("");
  const [userForm, setUserForm] = useState({
    username: "",
    email: "",
    first_name: "",
    last_name: "",
    role: "OFFICE_CLERK",
    password: "",
  });

  const { data: auditLogs } = useQuery<Paginated<AuditLog>>({
    queryKey: ["audit-logs"],
    queryFn: async () => (await api.get("/ops/audit-logs/")).data,
    enabled: isAdmin,
  });

  const { data: users } = useQuery<Paginated<User>>({
    queryKey: ["users"],
    queryFn: async () => (await api.get("/auth/users/")).data,
    enabled: isAdmin,
  });

  const { data: smsOutbox } = useQuery<Paginated<any>>({
    queryKey: ["sms-outbox"],
    queryFn: async () => (await api.get("/sms/outbox/")).data,
  });

  const triggerBackup = useMutation({
    mutationFn: async () => (await api.post("/ops/backup/", {})).data,
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["audit-logs"] });
      setMsg(`Online SQLite backup created: ${res.filename} (${Math.round(res.size_bytes / 1024)} KB)`);
    },
  });

  const createUser = useMutation({
    mutationFn: async () => (await api.post("/auth/users/", userForm)).data,
    onSuccess: (u) => {
      qc.invalidateQueries({ queryKey: ["users"] });
      setMsg(`Created user ${u.username} (${u.role})`);
      setUserForm({ username: "", email: "", first_name: "", last_name: "", role: "OFFICE_CLERK", password: "" });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Reports, Exports, SMS Outbox &amp; Admin</h1>
        <p className="text-sm text-slate-500">Excel/PDF exports, immutable audit trail, backups &amp; 3-role RBAC management.</p>
      </div>

      {msg && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{msg}</div>}

      {/* Exports */}
      <div className="card p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-900">Excel &amp; PDF Exports</h2>
        <div className="flex flex-wrap gap-2">
          <button className="btn-secondary text-xs" onClick={() => downloadProtectedFile("/ops/reports/households.xlsx", "mmws_households.xlsx")}>
            <Download className="h-3.5 w-3.5" /> Households &amp; Members (.xlsx)
          </button>
          <button className="btn-secondary text-xs" onClick={() => downloadProtectedFile("/ops/reports/qurbani.xlsx", "mmws_qurbani.xlsx")}>
            <Download className="h-3.5 w-3.5" /> Qurbani Allocations (.xlsx)
          </button>
          <button className="btn-secondary text-xs" onClick={() => downloadProtectedFile("/ops/reports/janaza.xlsx", "mmws_janaza.xlsx")}>
            <Download className="h-3.5 w-3.5" /> Janaza Registry (.xlsx)
          </button>
          {isTreasurerOrAdmin && (
            <>
              <button className="btn-secondary text-xs" onClick={() => downloadProtectedFile("/ops/reports/funds.xlsx", "mmws_funds_ledger.xlsx")}>
                <Download className="h-3.5 w-3.5" /> Segregated Funds Ledger (.xlsx)
              </button>
              <button className="btn-primary text-xs" onClick={() => downloadProtectedFile("/ops/reports/summary.pdf", "mmws_executive_summary.pdf")}>
                <Download className="h-3.5 w-3.5" /> Executive Summary (.pdf)
              </button>
            </>
          )}
          {isAdmin && (
            <button className="btn-primary text-xs" disabled={triggerBackup.isPending} onClick={() => triggerBackup.mutate()}>
              <DatabaseBackup className="h-3.5 w-3.5" /> Run Online SQLite Backup
            </button>
          )}
        </div>
      </div>

      {/* SMS Outbox */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">
          SMS Outbox (Notify.lk / SMSGo.lk — EN/SI/TA Unicode)
        </div>
        <div className="overflow-x-auto max-h-64">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-2">Phone</th>
                <th className="px-4 py-2">Lang</th>
                <th className="px-4 py-2">Provider</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {smsOutbox?.results.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-2 font-mono">{s.recipient_phone}</td>
                  <td className="px-4 py-2">{s.language}</td>
                  <td className="px-4 py-2">{s.provider}</td>
                  <td className="px-4 py-2"><span className="badge bg-slate-100 text-slate-700">{s.status}</span></td>
                  <td className="px-4 py-2 max-w-md truncate">{s.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* SUPER_ADMIN User Management */}
      {isAdmin && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="card p-5 space-y-3">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <UserPlus className="h-4 w-4 text-emerald-700" /> Create User (3 Roles Only)
            </h2>
            <input className="input-field text-xs" placeholder="Username" value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} />
            <input className="input-field text-xs" placeholder="Email" value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} />
            <div className="grid grid-cols-2 gap-2">
              <input className="input-field text-xs" placeholder="First Name" value={userForm.first_name} onChange={(e) => setUserForm({ ...userForm, first_name: e.target.value })} />
              <input className="input-field text-xs" placeholder="Last Name" value={userForm.last_name} onChange={(e) => setUserForm({ ...userForm, last_name: e.target.value })} />
            </div>
            <select className="input-field text-xs" value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}>
              <option value="OFFICE_CLERK">OFFICE_CLERK</option>
              <option value="TREASURER">TREASURER</option>
              <option value="SUPER_ADMIN">SUPER_ADMIN</option>
            </select>
            <input type="password" className="input-field text-xs" placeholder="Password (min 8 chars)" value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} />
            <button className="btn-primary w-full text-xs" disabled={!userForm.username || userForm.password.length < 8} onClick={() => createUser.mutate()}>
              Create User
            </button>
          </div>

          <div className="card overflow-hidden lg:col-span-2">
            <div className="border-b border-slate-200 px-4 py-3 text-sm font-semibold text-slate-900">Active Staff Users</div>
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-2">Username</th>
                  <th className="px-4 py-2">Email</th>
                  <th className="px-4 py-2">Role</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users?.results.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-2 font-semibold">{u.username}</td>
                    <td className="px-4 py-2 text-slate-500">{u.email}</td>
                    <td className="px-4 py-2"><span className="badge bg-emerald-100 text-emerald-800">{u.role}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Immutable Audit Log */}
      {isAdmin && (
        <div className="card overflow-hidden">
          <div className="border-b border-slate-200 px-4 py-3 flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Shield className="h-4 w-4 text-emerald-700" /> Append-Only Audit Log (Asia/Colombo)
          </div>
          <div className="overflow-x-auto max-h-96">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-2">Timestamp</th>
                  <th className="px-4 py-2">User</th>
                  <th className="px-4 py-2">Action</th>
                  <th className="px-4 py-2">Entity</th>
                  <th className="px-4 py-2">New Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs?.results.map((log) => (
                  <tr key={log.id}>
                    <td className="px-4 py-2 font-mono text-[11px] text-slate-500">{log.timestamp}</td>
                    <td className="px-4 py-2 font-medium">{log.username_snapshot}</td>
                    <td className="px-4 py-2 font-mono font-semibold text-emerald-800">{log.action}</td>
                    <td className="px-4 py-2">{log.entity_type} #{log.entity_id}</td>
                    <td className="px-4 py-2 max-w-xs truncate font-mono text-[11px] text-slate-600">
                      {log.new_value ? JSON.stringify(log.new_value) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RotateCcw, PlusCircle, MinusCircle, ShieldAlert } from "lucide-react";
import { api, formatLkr } from "../../lib/api";
import { Fund, FundTransaction, Paginated } from "../../types";

interface BalanceSheet {
  year: number;
  month: number;
  funds: Array<{
    fund_code: string;
    fund_name: string;
    opening_balance: string;
    total_credits: string;
    total_debits: string;
    closing_balance: string;
  }>;
  totals: {
    opening_balance: string;
    total_credits: string;
    total_debits: string;
    closing_balance: string;
  };
}

export const AccountingPage: React.FC = () => {
  const qc = useQueryClient();
  const now = new Date();
  const [selectedFund, setSelectedFund] = useState("");
  const [bsYear, setBsYear] = useState(now.getFullYear());
  const [bsMonth, setBsMonth] = useState(now.getMonth() + 1);

  const [donationForm, setDonationForm] = useState({
    fund_code: "SADAKAH",
    amount: "",
    description: "",
    reference_no: "",
  });
  const [expenseForm, setExpenseForm] = useState({
    fund: "",
    payee: "",
    category: "UTILITIES",
    amount: "",
    expense_date: now.toISOString().slice(0, 10),
    description: "",
  });
  const [reversalTarget, setReversalTarget] = useState<FundTransaction | null>(null);
  const [reversalReason, setReversalReason] = useState("");
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  const { data: funds } = useQuery<Fund[]>({
    queryKey: ["funds"],
    queryFn: async () => (await api.get("/accounting/funds/")).data,
  });

  const { data: txData } = useQuery<Paginated<FundTransaction>>({
    queryKey: ["fund-transactions", selectedFund],
    queryFn: async () =>
      (await api.get("/accounting/transactions/", { params: selectedFund ? { fund__code: selectedFund } : {} })).data,
  });

  const { data: balanceSheet } = useQuery<BalanceSheet>({
    queryKey: ["balance-sheet", bsYear, bsMonth],
    queryFn: async () => (await api.get("/accounting/balance-sheet/", { params: { year: bsYear, month: bsMonth } })).data,
  });

  const recordDonation = useMutation({
    mutationFn: async () => (await api.post("/accounting/transactions/record-donation/", donationForm)).data,
    onSuccess: (tx) => {
      qc.invalidateQueries({ queryKey: ["funds"] });
      qc.invalidateQueries({ queryKey: ["fund-transactions"] });
      qc.invalidateQueries({ queryKey: ["balance-sheet"] });
      setFeedback(`Posted immutable credit ${tx.tx_no} (${formatLkr(tx.amount)}).`);
      setError("");
      setDonationForm({ ...donationForm, amount: "", description: "", reference_no: "" });
    },
    onError: (err: any) => setError(err.response?.data?.detail || "Donation failed."),
  });

  const recordExpense = useMutation({
    mutationFn: async () =>
      (await api.post("/accounting/expenses/", { ...expenseForm, fund: Number(expenseForm.fund) })).data,
    onSuccess: (exp) => {
      qc.invalidateQueries({ queryKey: ["funds"] });
      qc.invalidateQueries({ queryKey: ["fund-transactions"] });
      qc.invalidateQueries({ queryKey: ["balance-sheet"] });
      setFeedback(`Recorded expense voucher ${exp.voucher_no} (${formatLkr(exp.amount)}).`);
      setError("");
      setExpenseForm({ ...expenseForm, payee: "", amount: "", description: "" });
    },
    onError: (err: any) => setError(err.response?.data?.detail || "Expense failed."),
  });

  const reverseTx = useMutation({
    mutationFn: async () =>
      (await api.post(`/accounting/transactions/${reversalTarget!.id}/reverse/`, { reason: reversalReason })).data,
    onSuccess: (rev) => {
      qc.invalidateQueries({ queryKey: ["funds"] });
      qc.invalidateQueries({ queryKey: ["fund-transactions"] });
      qc.invalidateQueries({ queryKey: ["balance-sheet"] });
      setFeedback(`Reversal posted: ${rev.tx_no}. Original row remains immutable.`);
      setReversalTarget(null);
      setReversalReason("");
    },
    onError: (err: any) => setError(err.response?.data?.detail || "Reversal failed."),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Segregated Accounting &amp; Immutable Ledgers</h1>
          <p className="text-sm text-slate-500">
            5 isolated funds with double-entry rows enforced by Django &amp; SQLite triggers. Corrections use reversals only.
          </p>
        </div>
        <div className="flex items-center gap-1.5 rounded-lg bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800 border border-amber-200">
          <ShieldAlert className="h-4 w-4" /> Cross-Fund Transfers Disabled
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{feedback}</div>}
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-sm text-rose-700">{error}</div>}

      {/* 5 Fund Cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {funds?.map((f) => (
          <button
            key={f.code}
            onClick={() => setSelectedFund(selectedFund === f.code ? "" : f.code)}
            className={`card p-4 text-left transition ${
              selectedFund === f.code ? "border-emerald-600 ring-2 ring-emerald-600/20" : "hover:bg-slate-50"
            }`}
          >
            <div className="text-xs font-bold uppercase text-emerald-800">{f.code}</div>
            <div className="mt-1 text-lg font-bold text-slate-900">{formatLkr(f.balance)}</div>
            <div className="mt-2 text-[11px] text-slate-500">
              Dr: {Number(f.total_debits).toLocaleString()} · Cr: {Number(f.total_credits).toLocaleString()}
            </div>
          </button>
        ))}
      </div>

      {/* Donation & Expense Forms */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="card p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <PlusCircle className="h-4 w-4 text-emerald-700" /> Record Direct Donation (Credit)
          </h2>
          <div className="grid grid-cols-2 gap-2">
            <select className="input-field" value={donationForm.fund_code} onChange={(e) => setDonationForm({ ...donationForm, fund_code: e.target.value })}>
              {funds?.map((f) => <option key={f.code} value={f.code}>{f.code}</option>)}
            </select>
            <input type="number" className="input-field" placeholder="Amount (LKR)" value={donationForm.amount} onChange={(e) => setDonationForm({ ...donationForm, amount: e.target.value })} />
          </div>
          <input className="input-field" placeholder="Description / Donor name" value={donationForm.description} onChange={(e) => setDonationForm({ ...donationForm, description: e.target.value })} />
          <input className="input-field" placeholder="Reference / Receipt # (optional)" value={donationForm.reference_no} onChange={(e) => setDonationForm({ ...donationForm, reference_no: e.target.value })} />
          <button className="btn-primary w-full" disabled={!donationForm.amount || !donationForm.description} onClick={() => recordDonation.mutate()}>
            Post Credit Entry
          </button>
        </div>

        <div className="card p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <MinusCircle className="h-4 w-4 text-rose-600" /> Record Expense Voucher (Debit)
          </h2>
          <div className="grid grid-cols-2 gap-2">
            <select className="input-field" value={expenseForm.fund} onChange={(e) => setExpenseForm({ ...expenseForm, fund: e.target.value })}>
              <option value="">Select Fund...</option>
              {funds?.map((f) => <option key={f.id} value={f.id}>{f.code}</option>)}
            </select>
            <input type="number" className="input-field" placeholder="Amount (LKR)" value={expenseForm.amount} onChange={(e) => setExpenseForm({ ...expenseForm, amount: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input className="input-field" placeholder="Payee" value={expenseForm.payee} onChange={(e) => setExpenseForm({ ...expenseForm, payee: e.target.value })} />
            <input className="input-field" placeholder="Category (e.g. UTILITIES)" value={expenseForm.category} onChange={(e) => setExpenseForm({ ...expenseForm, category: e.target.value })} />
          </div>
          <input className="input-field" placeholder="Expense description" value={expenseForm.description} onChange={(e) => setExpenseForm({ ...expenseForm, description: e.target.value })} />
          <button className="btn-danger w-full" disabled={!expenseForm.fund || !expenseForm.amount || !expenseForm.payee || !expenseForm.description} onClick={() => recordExpense.mutate()}>
            Post Expense Voucher
          </button>
        </div>
      </div>

      {/* Immutable Ledger Table */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-4 py-3 flex items-center justify-between">
          <span className="text-sm font-semibold text-slate-900">
            Immutable Double-Entry Ledger {selectedFund ? `(${selectedFund})` : "(All Funds)"}
          </span>
          {selectedFund && (
            <button className="text-xs text-emerald-700 hover:underline" onClick={() => setSelectedFund("")}>
              Clear Filter
            </button>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-2.5">TX No</th>
                <th className="px-4 py-2.5">Date</th>
                <th className="px-4 py-2.5">Fund</th>
                <th className="px-4 py-2.5">DR / CR Accounts</th>
                <th className="px-4 py-2.5">Amount</th>
                <th className="px-4 py-2.5">Description</th>
                <th className="px-4 py-2.5">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {txData?.results.map((tx) => (
                <tr key={tx.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold text-slate-800">{tx.tx_no}</td>
                  <td className="px-4 py-2.5 text-slate-500">{tx.transaction_date}</td>
                  <td className="px-4 py-2.5"><span className="badge bg-slate-100 text-slate-700">{tx.fund_code}</span></td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600">
                    <div>DR: {tx.debit_account}</div>
                    <div>CR: {tx.credit_account}</div>
                  </td>
                  <td className={`px-4 py-2.5 font-bold ${tx.entry_type === "CREDIT" ? "text-emerald-700" : "text-rose-700"}`}>
                    {tx.entry_type === "CREDIT" ? "+" : "-"} {formatLkr(tx.amount)}
                  </td>
                  <td className="px-4 py-2.5 max-w-xs truncate text-slate-600">{tx.description}</td>
                  <td className="px-4 py-2.5">
                    {tx.is_reversed ? (
                      <span className="badge bg-amber-100 text-amber-800">Reversed</span>
                    ) : tx.source_module === "REVERSAL" ? (
                      <span className="badge bg-indigo-100 text-indigo-700">Reversal Entry</span>
                    ) : (
                      <button
                        className="btn-secondary px-2 py-1 text-[11px]"
                        onClick={() => { setReversalTarget(tx); setReversalReason(""); }}
                      >
                        <RotateCcw className="h-3 w-3" /> Reverse
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Monthly Balance Sheet */}
      {balanceSheet && (
        <div className="card overflow-hidden">
          <div className="border-b border-slate-200 px-4 py-3 flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-semibold text-slate-900">Monthly Balance Sheet (Asia/Colombo)</span>
            <div className="flex items-center gap-2">
              <input type="number" className="input-field w-24 py-1 text-xs" value={bsYear} onChange={(e) => setBsYear(Number(e.target.value))} />
              <input type="number" min={1} max={12} className="input-field w-16 py-1 text-xs" value={bsMonth} onChange={(e) => setBsMonth(Number(e.target.value))} />
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Fund</th>
                  <th className="px-4 py-2.5 text-right">Opening</th>
                  <th className="px-4 py-2.5 text-right">Credits</th>
                  <th className="px-4 py-2.5 text-right">Debits</th>
                  <th className="px-4 py-2.5 text-right">Closing</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {balanceSheet.funds.map((f) => (
                  <tr key={f.fund_code}>
                    <td className="px-4 py-2.5 font-semibold">{f.fund_code} — {f.fund_name}</td>
                    <td className="px-4 py-2.5 text-right">{formatLkr(f.opening_balance)}</td>
                    <td className="px-4 py-2.5 text-right text-emerald-700">{formatLkr(f.total_credits)}</td>
                    <td className="px-4 py-2.5 text-right text-rose-700">{formatLkr(f.total_debits)}</td>
                    <td className="px-4 py-2.5 text-right font-bold">{formatLkr(f.closing_balance)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Reversal Modal */}
      {reversalTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl space-y-4">
            <h3 className="text-lg font-bold">Reverse {reversalTarget.tx_no}</h3>
            <p className="text-xs text-slate-600">
              This posts an opposite immutable entry of {formatLkr(reversalTarget.amount)} in <b>{reversalTarget.fund_code}</b>. The original row stays untouched.
            </p>
            <textarea
              className="input-field"
              rows={3}
              placeholder="Mandatory reason for reversal..."
              value={reversalReason}
              onChange={(e) => setReversalReason(e.target.value)}
            />
            <div className="flex justify-end gap-2">
              <button className="btn-secondary" onClick={() => setReversalTarget(null)}>Cancel</button>
              <button className="btn-danger" disabled={reversalReason.trim().length < 3} onClick={() => reverseTx.mutate()}>
                Confirm Reversal
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AccountingPage } from "./features/accounting/AccountingPage";
import { LoginPage } from "./features/auth/LoginPage";
import { RoleGuard } from "./features/auth/RoleGuard";
import { CertificatesPage } from "./features/certificates/CertificatesPage";
import { HouseholdsPage } from "./features/households/HouseholdsPage";
import { JanazaPage } from "./features/janaza/JanazaPage";
import { JummaTillPage } from "./features/jumma_till/JummaTillPage";
import { QurbaniPage } from "./features/qurbani/QurbaniPage";
import { DashboardPage } from "./features/reports/DashboardPage";
import { ReportsPage } from "./features/reports/ReportsPage";
import { SandhaPage } from "./features/sandha/SandhaPage";

const ALL_ROLES = ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] as const;
const FINANCE_ROLES = ["SUPER_ADMIN", "TREASURER"] as const;

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route
        element={
          <RoleGuard allowedRoles={[...ALL_ROLES]}>
            <Layout />
          </RoleGuard>
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/households" element={<HouseholdsPage />} />
        <Route path="/sandha" element={<SandhaPage />} />
        <Route path="/janaza" element={<JanazaPage />} />
        <Route path="/qurbani" element={<QurbaniPage />} />
        <Route path="/certificates" element={<CertificatesPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route
          path="/jumma-till"
          element={
            <RoleGuard allowedRoles={[...FINANCE_ROLES]}>
              <JummaTillPage />
            </RoleGuard>
          }
        />
        <Route
          path="/accounting"
          element={
            <RoleGuard allowedRoles={[...FINANCE_ROLES]}>
              <AccountingPage />
            </RoleGuard>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

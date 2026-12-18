import React from "react";
import { Navigate } from "react-router-dom";
import { UserRole } from "../../types";
import { useAuth } from "./AuthContext";

export const RoleGuard: React.FC<{
  allowedRoles: UserRole[];
  children: React.ReactNode;
}> = ({ allowedRoles, children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading MMWS...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (!allowedRoles.includes(user.role)) {
    return (
      <div className="mx-auto mt-16 max-w-md rounded-xl border border-rose-200 bg-rose-50 p-6 text-center">
        <h2 className="text-lg font-semibold text-rose-800">Access Restricted</h2>
        <p className="mt-2 text-sm text-rose-700">
          Your role ({user.role}) does not have permission to view this page.
        </p>
      </div>
    );
  }
  return <>{children}</>;
};

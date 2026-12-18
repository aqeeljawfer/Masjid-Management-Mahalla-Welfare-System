import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Coins,
  FileText,
  HeartHandshake,
  Home,
  Landmark,
  LogOut,
  Menu,
  MoonStar,
  Receipt,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { useAuth } from "../features/auth/AuthContext";
import { UserRole } from "../types";

interface NavItem {
  to: string;
  label: string;
  icon: React.FC<{ className?: string }>;
  roles: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", icon: Home, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
  { to: "/households", label: "Households", icon: Users, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
  { to: "/sandha", label: "Sandha", icon: Receipt, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
  { to: "/janaza", label: "Janaza", icon: HeartHandshake, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
  { to: "/qurbani", label: "Qurbani", icon: MoonStar, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
  { to: "/jumma-till", label: "Jumma Till", icon: Coins, roles: ["SUPER_ADMIN", "TREASURER"] },
  { to: "/accounting", label: "Accounting", icon: Landmark, roles: ["SUPER_ADMIN", "TREASURER"] },
  { to: "/certificates", label: "Certificates", icon: FileText, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
  { to: "/reports", label: "Reports & Admin", icon: BarChart3, roles: ["SUPER_ADMIN", "TREASURER", "OFFICE_CLERK"] },
];

export const Layout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const visibleItems = NAV_ITEMS.filter((item) => user && item.roles.includes(user.role));

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden no-print"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`no-print fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-emerald-950 text-emerald-50 transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-emerald-800/60 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Wallet className="h-6 w-6 text-emerald-300" />
            <div>
              <div className="text-base font-bold leading-tight text-white">MMWS</div>
              <div className="text-[11px] text-emerald-300">Sri Lanka · Asia/Colombo</div>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-emerald-200">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {visibleItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? "bg-emerald-700 text-white shadow-sm"
                      : "text-emerald-100/80 hover:bg-emerald-900 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-emerald-800/60 p-4">
          <div className="mb-3">
            <div className="truncate text-sm font-semibold text-white">
              {user?.first_name ? `${user.first_name} ${user.last_name}`.trim() : user?.username}
            </div>
            <div className="text-xs text-emerald-300">{user?.role}</div>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-emerald-700 px-3 py-2 text-xs font-medium text-emerald-100 hover:bg-emerald-900"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="no-print sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:px-6">
          <button
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="text-sm font-semibold text-slate-800">
            Masjid Management &amp; Mahalla Welfare System
          </div>
          <div className="text-xs text-slate-500">
            Role: <span className="font-semibold text-emerald-700">{user?.role}</span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

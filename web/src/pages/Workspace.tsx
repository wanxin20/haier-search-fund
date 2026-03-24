import { NavLink, Outlet } from "react-router-dom";
import { useLogout } from "../hooks/useAuth";
import { useAuthStore } from "../stores/auth";

const navItems = [
  { to: "/chat", label: "Chat" },
  { to: "/skills", label: "Skills" },
  { to: "/knowledge", label: "Knowledge" },
  { to: "/workflow", label: "Workflow" },
  { to: "/memory", label: "Memory" },
  { to: "/settings", label: "Settings" },
];

export default function Workspace() {
  const user = useAuthStore((s) => s.user);
  const logout = useLogout();

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <aside className="flex w-60 flex-col bg-slate-800 text-white">
        <div className="px-4 py-5">
          <h2 className="text-lg font-semibold">Haier Search Fund</h2>
          <p className="text-sm text-slate-400">{user?.username}</p>
        </div>

        <nav className="flex-1 space-y-1 px-2">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `block rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-slate-700 text-white"
                    : "text-slate-300 hover:bg-slate-700 hover:text-white"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-700 p-4">
          <button
            onClick={logout}
            className="w-full rounded-lg px-3 py-2 text-sm text-slate-300 hover:bg-slate-700 hover:text-white"
          >
            Log out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto bg-gray-50">
        <Outlet />
      </main>
    </div>
  );
}

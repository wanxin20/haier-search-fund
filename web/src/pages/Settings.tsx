import { useAuthStore } from "../stores/auth";

export default function Settings() {
  const user = useAuthStore((s) => s.user);

  return (
    <div className="p-6">
      <h1 className="mb-6 text-2xl font-bold text-gray-900">Settings</h1>

      <div className="max-w-2xl space-y-6">
        {/* Profile */}
        <section className="rounded-lg border border-gray-200 bg-white p-6">
          <h2 className="mb-4 text-lg font-semibold text-gray-800">Profile</h2>
          <div className="space-y-3">
            <div>
              <label className="block text-sm font-medium text-gray-600">
                Username
              </label>
              <p className="text-gray-900">{user?.username ?? "-"}</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-600">
                Email
              </label>
              <p className="text-gray-900">{user?.email ?? "-"}</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-600">
                Role
              </label>
              <p className="text-gray-900">{user?.role ?? "-"}</p>
            </div>
          </div>
        </section>

        {/* LLM Configuration */}
        <section className="rounded-lg border border-gray-200 bg-white p-6">
          <h2 className="mb-4 text-lg font-semibold text-gray-800">
            LLM Configuration
          </h2>
          <p className="text-sm text-gray-500">
            Configure model provider, API keys, and default parameters.
          </p>
        </section>

        {/* Agent Configuration */}
        <section className="rounded-lg border border-gray-200 bg-white p-6">
          <h2 className="mb-4 text-lg font-semibold text-gray-800">
            Agent Configuration
          </h2>
          <p className="text-sm text-gray-500">
            Configure system prompts, tool permissions, and behavior defaults.
          </p>
        </section>
      </div>
    </div>
  );
}

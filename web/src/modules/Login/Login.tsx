import { useState } from "react";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ShieldCheck, ExternalLink } from "lucide-react";

interface LoginProps {
  onSSOLogin: (username: string, password: string) => Promise<boolean>;
  onSSORedirect: () => Promise<void>;
  loading: boolean;
  error: string | null;
}

export default function Login({ onSSOLogin, onSSORedirect, loading, error }: LoginProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username || !password) return;
    await onSSOLogin(username, password);
  };

  const handleSSORedirect = async () => {
    await onSSORedirect();
  };

  return (
    <div className="flex min-h-screen items-center justify-center" style={{ background: 'var(--page-bg)' }}>
      <div className="w-full max-w-sm space-y-6 rounded-2xl p-8" style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}>
        <div className="text-center">
          <h1 className="text-2xl font-bold tracking-tight text-zinc-50">海尔·搜索基金</h1>
          <p className="mt-2 text-sm text-zinc-400">海尔统一身份认证登录</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="username" className="text-sm font-medium text-zinc-300">
              工号
            </label>
            <Input
              id="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="请输入海尔工号"
              autoComplete="username"
              disabled={loading}
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="password" className="text-sm font-medium text-zinc-300">
              密码
            </label>
            <Input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="请输入密码"
              autoComplete="current-password"
              disabled={loading}
            />
          </div>

          {error && <p className="text-sm text-red-400">{error}</p>}

          <Button type="submit" className="w-full cursor-pointer" disabled={loading || !username || !password}>
            <ShieldCheck className="w-4 h-4 mr-1.5" />
            {loading ? "登录中..." : "登录"}
          </Button>
        </form>

        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-zinc-800" />
          </div>
          <div className="relative flex justify-center text-xs">
            <span className="bg-zinc-950 px-2 text-zinc-500">或</span>
          </div>
        </div>

        <Button
          variant="outline"
          className="w-full border-zinc-700 text-zinc-300 hover:text-zinc-100 cursor-pointer"
          disabled={loading}
          onClick={handleSSORedirect}
        >
          <ExternalLink className="w-4 h-4 mr-1.5" />
          跳转海尔统一认证页面登录
        </Button>

      </div>
    </div>
  );
}

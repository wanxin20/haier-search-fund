import { useState, useEffect } from 'react';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';
import { cloudBaseUrl, CLOUD_URL_KEY } from '../../lib/cloud-api';
import { Server } from 'lucide-react';

interface LoginProps {
  onLogin: (username: string, password: string) => Promise<boolean>;
  loading: boolean;
  error: string | null;
}

export default function Login({ onLogin, loading, error }: LoginProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [serverUrl, setServerUrl] = useState('');
  const [showServer, setShowServer] = useState(false);

  useEffect(() => {
    setServerUrl(cloudBaseUrl());
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username || !password) return;
    // 登录前保存用户设置的服务器地址
    if (serverUrl.trim()) {
      localStorage.setItem(CLOUD_URL_KEY, serverUrl.trim().replace(/\/+$/, ''));
    }
    await onLogin(username, password);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-950">
      <div className="w-full max-w-sm space-y-6 rounded-lg border border-zinc-800 p-8 shadow-sm">
        <div className="text-center">
          <h1 className="text-2xl font-bold tracking-tight text-zinc-50">海尔·搜索基金</h1>
          <p className="mt-2 text-sm text-zinc-400">登录以继续</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="username" className="text-sm font-medium text-zinc-300">
              用户名
            </label>
            <Input
              id="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="请输入用户名"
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

          {error && (
            <p className="text-sm text-red-400">{error}</p>
          )}

          <Button type="submit" className="w-full" disabled={loading || !username || !password}>
            {loading ? '登录中...' : '登录'}
          </Button>
        </form>

        {/* 服务器地址设置 */}
        <div className="border-t border-zinc-800 pt-4">
          <button
            type="button"
            onClick={() => setShowServer(!showServer)}
            className="flex items-center gap-1.5 text-xs text-zinc-500 hover:text-zinc-300 transition-colors w-full"
          >
            <Server className="w-3 h-3" />
            <span>服务器: {serverUrl || '未设置'}</span>
          </button>
          {showServer && (
            <div className="mt-2">
              <Input
                value={serverUrl}
                onChange={(e) => setServerUrl(e.target.value)}
                placeholder="https://api.example.com"
                className="text-xs h-8"
              />
              <p className="text-[10px] text-zinc-600 mt-1">修改后点击登录生效</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

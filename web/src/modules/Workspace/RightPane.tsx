import React, { useState, useEffect, useRef, useMemo } from 'react';
import { Wrench, Code, BarChart3, RefreshCw, Cpu, AlertCircle } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Badge } from '../../components/ui/badge';
import { Button } from '../../components/ui/button';
import { getSkills, type SkillInfo } from '../../lib/api';
import { type ChatMessage, type ArtifactEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';

interface RightPaneProps {
  messages: ChatMessage[];
}

export function RightPane({ messages }: RightPaneProps) {
  // Collect all artifacts from all assistant messages
  const artifacts = useMemo(() => {
    const all: { artifact: ArtifactEvent; turnIndex: number }[] = [];
    messages.forEach((msg, i) => {
      if (msg.role === 'assistant' && msg.artifacts) {
        msg.artifacts.forEach((a) => all.push({ artifact: a, turnIndex: i }));
      }
    });
    return all;
  }, [messages]);

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden">
      <div className="p-4 border-b border-zinc-800 shrink-0 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-zinc-100 flex items-center gap-2">
          <Wrench className="w-5 h-5 text-indigo-400" />
          技能与结果
        </h2>
        {artifacts.length > 0 && (
          <Badge variant="secondary" className="text-[10px] bg-indigo-500/10 text-indigo-400">
            {artifacts.length} 个产物
          </Badge>
        )}
      </div>

      <Tabs defaultValue={artifacts.length > 0 ? 'artifacts' : 'skills'} className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 pt-4 shrink-0">
          <TabsList className="w-full grid grid-cols-2 bg-zinc-900 border border-zinc-800">
            <TabsTrigger value="skills" className="text-xs text-zinc-400 hover:text-white transition-colors">已安装技能</TabsTrigger>
            <TabsTrigger value="artifacts" className="text-xs text-zinc-400 hover:text-white transition-colors">
              产物
              {artifacts.length > 0 && (
                <span className="ml-1.5 px-1.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-400 text-[9px]">
                  {artifacts.length}
                </span>
              )}
            </TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="skills" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
          <SkillsTab />
        </TabsContent>

        <TabsContent value="artifacts" className="flex-1 overflow-hidden flex flex-col mt-0 p-0">
          <ArtifactsTab artifacts={artifacts} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

// ── Artifacts Tab ──

function ArtifactsTab({ artifacts }: { artifacts: { artifact: ArtifactEvent; turnIndex: number }[] }) {
  if (artifacts.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center p-4">
        <div className="text-center text-zinc-500">
          <BarChart3 className="w-10 h-10 mx-auto mb-3 text-zinc-700" />
          <p className="text-sm">对话中产生的图表和文档将显示在这里</p>
          <p className="text-xs mt-1 text-zinc-600">让 Agent 生成图表或分析数据试试</p>
        </div>
      </div>
    );
  }

  return (
    <ScrollArea className="flex-1">
      <div className="space-y-4 p-4">
        {artifacts.map((item, i) => (
          <div key={i} className="space-y-2">
            <div className="flex items-center gap-2 text-xs text-zinc-500">
              <Badge variant="outline" className="text-[10px] text-indigo-400 border-indigo-500/30">
                {item.artifact.artifact_type}
              </Badge>
              <span>对话轮次 #{item.turnIndex + 1}</span>
            </div>
            <ArtifactRenderer artifact={item.artifact} />
          </div>
        ))}
      </div>
    </ScrollArea>
  );
}

// ── Skills Tab ──

function SkillsTab() {
  const [skills, setSkills] = useState<SkillInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const reqId = useRef(0);

  const load = async () => {
    const id = ++reqId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await getSkills();
      if (id !== reqId.current) return;
      setSkills(data);
    } catch (e: unknown) {
      if (id !== reqId.current) return;
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      if (id === reqId.current) setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  return (
    <>
      <div className="flex items-center justify-between mb-3 shrink-0">
        <div className="text-xs font-medium text-zinc-400 uppercase tracking-wider">已安装</div>
        <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-zinc-100" onClick={load}>
          <RefreshCw className="w-3 h-3" />
        </Button>
      </div>

      <ScrollArea className="flex-1 -mx-4 px-4">
        {loading && <div className="text-sm text-zinc-500 py-4 text-center">加载中...</div>}
        {error && (
          <div className="flex items-center gap-2 text-sm text-red-400 py-4">
            <AlertCircle className="w-4 h-4" /> {error}
          </div>
        )}
        {!loading && !error && skills.length === 0 && (
          <div className="text-center py-8">
            <Wrench className="w-8 h-8 mx-auto mb-2 text-zinc-700" />
            <p className="text-sm text-zinc-500">暂无已安装技能</p>
            <p className="text-xs text-zinc-600 mt-1">在技能中心安装技能后将显示在这里</p>
          </div>
        )}
        <div className="space-y-3">
          {skills.map((skill) => (
            <div key={skill.name}>
              <SkillCard skill={skill} />
            </div>
          ))}
        </div>
      </ScrollArea>
    </>
  );
}

function SkillCard({ skill }: { skill: SkillInfo }) {
  const isLocal = skill.type === 'internal';
  return (
    <div className="p-4 rounded-xl border bg-zinc-900 border-zinc-800 hover:border-zinc-700 transition-all">
      <div className="flex justify-between items-start mb-2">
        <div className="flex items-center gap-2">
          {isLocal ? <Cpu className="w-3.5 h-3.5 text-emerald-400" /> : <Code className="w-3.5 h-3.5 text-indigo-400" />}
          <h3 className="font-medium text-sm text-zinc-200">{skill.name}</h3>
        </div>
        <Badge variant="secondary" className="text-[10px] bg-zinc-800 text-zinc-400">
          v{skill.version}
        </Badge>
      </div>
      <p className="text-xs text-zinc-400 mb-3 line-clamp-2">{skill.description}</p>
      <div className="flex items-center gap-1.5">
        <Badge variant="secondary" className={`text-[10px] px-1.5 py-0 border ${
          isLocal ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-indigo-500/10 text-indigo-400 border-indigo-500/20'
        }`}>
          {isLocal ? '本地' : '外部'}
        </Badge>
        {!skill.enabled && (
          <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-zinc-800 text-zinc-500 border-transparent">
            已禁用
          </Badge>
        )}
      </div>
    </div>
  );
}

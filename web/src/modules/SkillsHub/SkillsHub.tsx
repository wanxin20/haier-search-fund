import { useState } from 'react';
import { Search, Plus } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Tabs, TabsList, TabsTrigger } from '../../components/ui/tabs';
import type { CloudSkill } from '../../lib/cloud-api';
import { DiscoverView } from './DiscoverView';
import { BuilderView } from './BuilderView';

export function SkillsHub() {
  const [view, setView] = useState<'discover' | 'builder'>('discover');
  const [selectedSkill, setSelectedSkill] = useState<CloudSkill | null>(null);
  const [skillSearch, setSkillSearch] = useState('');

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 overflow-hidden">
      {/* Header */}
      <div className="h-16 border-b border-zinc-800 flex items-center justify-between px-8 shrink-0 bg-zinc-900/50">
        <div className="flex items-center gap-4">
          <h1 className="text-xl font-semibold text-zinc-100">技能中心</h1>
          <div className="h-6 w-px bg-zinc-800 mx-2"></div>
          <Tabs value={view} onValueChange={(v) => setView(v as 'discover' | 'builder')} className="w-[200px]">
            <TabsList className="grid w-full grid-cols-2 bg-zinc-900 border border-zinc-800">
              <TabsTrigger value="discover" className="text-zinc-400 hover:text-white transition-colors">发现</TabsTrigger>
              <TabsTrigger value="builder" className="text-zinc-400 hover:text-white transition-colors">构建器</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>

        {view === 'discover' && (
          <div className="flex items-center gap-4">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-zinc-400" />
              <Input
                placeholder="搜索技能..."
                value={skillSearch}
                onChange={(e) => setSkillSearch(e.target.value)}
                className="pl-9 bg-zinc-900 border-zinc-800 h-9"
              />
            </div>
            <Button onClick={() => setView('builder')} className="bg-indigo-600 hover:bg-indigo-700 text-white h-9">
              <Plus className="w-4 h-4 mr-2" />
              创建技能
            </Button>
          </div>
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-hidden relative">
        {view === 'discover' ? (
          <DiscoverView
            selectedSkill={selectedSkill}
            setSelectedSkill={setSelectedSkill}
            searchQuery={skillSearch}
          />
        ) : (
          <BuilderView />
        )}
      </div>
    </div>
  );
}

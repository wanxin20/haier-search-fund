import { useState, useEffect } from 'react';
import { Search, Plus } from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Button } from '../../components/ui/button';
import { Tabs, TabsList, TabsTrigger } from '../../components/ui/tabs';
import { getCloudCategories, type CloudSkillCategory } from '../../lib/cloud-api';
import { DiscoverView } from './DiscoverView';
import { BuilderView } from './BuilderView';

export function SkillsHub() {
  const [view, setView] = useState<'discover' | 'builder'>('discover');
  const [skillSearch, setSkillSearch] = useState('');
  const [categories, setCategories] = useState<CloudSkillCategory[]>([]);

  useEffect(() => {
    getCloudCategories().then(setCategories).catch(() => {});
  }, []);

  return (
    <div className="flex-1 flex flex-col h-full bg-white overflow-hidden">
      {/* Header */}
      <div className="h-14 border-b border-gray-200 flex items-center justify-between px-8 shrink-0">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-semibold text-gray-900">技能中心</h1>
          <div className="h-5 w-px bg-gray-200 mx-2"></div>
          <Tabs value={view} onValueChange={(v) => setView(v as 'discover' | 'builder')} className="w-[200px]">
            <TabsList className="grid w-full grid-cols-2 bg-gray-100 border border-gray-200">
              <TabsTrigger value="discover" className="text-gray-500 hover:text-gray-900 transition-colors">发现</TabsTrigger>
              <TabsTrigger value="builder" className="text-gray-500 hover:text-gray-900 transition-colors">构建器</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>

        {view === 'discover' && (
          <div className="flex items-center gap-4">
            <div className="relative w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" />
              <Input
                placeholder="搜索技能..."
                value={skillSearch}
                onChange={(e) => setSkillSearch(e.target.value)}
                className="pl-9 bg-gray-50 border-gray-200 h-9 text-gray-900 placeholder:text-gray-400"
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
          <DiscoverView searchQuery={skillSearch} categories={categories} />
        ) : (
          <BuilderView categories={categories} />
        )}
      </div>
    </div>
  );
}

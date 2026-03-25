export interface Skill {
  id: string;
  name: string;
  description: string;
  team: string;
  version: string;
  rating: number;
  downloads: string;
  isLocal: boolean;
  category: 'Sourcing' | 'Execution' | 'Portfolio' | 'Exit';
}

export interface AgentTeam {
  name: string;
  description: string;
  skills: Skill[];
}

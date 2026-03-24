import type { SkillDTO } from "../../services/server";
import SkillCard from "./SkillCard";

interface SkillGridProps {
  skills: SkillDTO[];
  onToggle?: (id: string, enabled: boolean) => void;
}

export default function SkillGrid({ skills, onToggle }: SkillGridProps) {
  if (skills.length === 0) {
    return <p className="text-sm text-gray-500">No skills available.</p>;
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {skills.map((skill) => (
        <SkillCard key={skill.id} skill={skill} onToggle={onToggle} />
      ))}
    </div>
  );
}

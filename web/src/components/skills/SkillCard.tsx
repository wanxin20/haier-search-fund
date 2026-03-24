import type { SkillDTO } from "../../services/server";

interface SkillCardProps {
  skill: SkillDTO;
  onToggle?: (id: string, enabled: boolean) => void;
}

export default function SkillCard({ skill, onToggle }: SkillCardProps) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm transition-shadow hover:shadow-md">
      <div className="mb-2 flex items-start justify-between">
        <h3 className="font-semibold text-gray-900">{skill.name}</h3>
        <button
          onClick={() => onToggle?.(skill.id, !skill.enabled)}
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            skill.enabled
              ? "bg-green-100 text-green-700"
              : "bg-gray-100 text-gray-500"
          }`}
        >
          {skill.enabled ? "On" : "Off"}
        </button>
      </div>
      <p className="text-sm text-gray-600">{skill.description}</p>
      <span className="mt-2 inline-block rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
        {skill.category}
      </span>
    </div>
  );
}

import { useQuery } from "@tanstack/react-query";
import { useAuthStore } from "../stores/auth";
import { listSkills } from "../services/server";
import SkillGrid from "../components/skills/SkillGrid";

export default function Skills() {
  const token = useAuthStore((s) => s.token);
  const { data: skills, isLoading } = useQuery({
    queryKey: ["skills"],
    queryFn: () => listSkills({ token: token ?? undefined }),
    enabled: !!token,
  });

  return (
    <div className="p-6">
      <h1 className="mb-6 text-2xl font-bold text-gray-900">Skills</h1>
      {isLoading ? (
        <p className="text-gray-500">Loading skills...</p>
      ) : (
        <SkillGrid skills={skills ?? []} />
      )}
    </div>
  );
}

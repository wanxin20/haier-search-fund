import { MarkdownContent } from '../../components/MarkdownContent';

interface StepSummaryCardProps {
  result: string;
}

export function StepSummaryCard({ result }: StepSummaryCardProps) {
  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/80 p-4">
      <div className="text-sm text-zinc-300 leading-relaxed">
        <MarkdownContent content={result} />
      </div>
    </div>
  );
}

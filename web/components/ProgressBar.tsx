type Props = { completedLessons: number; totalLessons: number; percent: number };

export default function ProgressBar({ completedLessons, totalLessons, percent }: Props) {
  if (totalLessons === 0) return null;
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <p className="text-sm font-medium text-ink-soft">
        {completedLessons} of {totalLessons} lessons completed · {percent}%
      </p>
      <progress
        aria-label="Course progress"
        value={percent}
        max={100}
        className="h-2 w-full overflow-hidden rounded-full bg-brand-50 accent-brand-600"
      />
    </div>
  );
}

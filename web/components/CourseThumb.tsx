import {
  BookOpen,
  Brain,
  Cloud,
  Code2,
  Container,
  Database,
  Network,
  Palette,
  Server,
  Share2,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Terminal,
  Workflow,
  type LucideProps,
} from "lucide-react";
import type { ComponentType } from "react";
import { cx } from "@/lib/cx";

// Keyword in the course id → icon. Courses have no uploaded cover images, so covers are generated.
const ICONS: [string, ComponentType<LucideProps>][] = [
  ["frontend", Code2],
  ["backend", Server],
  ["database", Database],
  ["postgres", Database],
  ["security", ShieldCheck],
  ["ai", Sparkles],
  ["python", Terminal],
  ["data-structures", Network],
  ["devops", Container],
  ["docker", Container],
  ["machine", Brain],
  ["ux", Palette],
  ["design", Palette],
  ["distributed", Share2],
  ["mobile", Smartphone],
  ["cloud", Cloud],
  ["api", Workflow],
];

const PALETTES = [
  ["#0056d2", "#5b9bff"],
  ["#0f766e", "#2dd4bf"],
  ["#6d28d9", "#c084fc"],
  ["#b45309", "#fbbf24"],
  ["#be123c", "#fb7185"],
  ["#0e7490", "#67e8f9"],
  ["#15803d", "#86efac"],
  ["#1e3a8a", "#818cf8"],
];

// FNV-1a: spreads similar ids over different palettes.
function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h;
}

function iconIndex(id: string): number {
  const parts = id.split("-");
  return ICONS.findIndex(([key]) => (key.includes("-") ? id.includes(key) : parts.includes(key)));
}

/** Renders the topic icon; the component is chosen from a static table, not created during render. */
function TopicIcon({ id, className }: { id: string; className: string }) {
  const index = iconIndex(id);
  const props = { className, strokeWidth: 1.75 };
  if (index < 0) return <BookOpen {...props} />;
  const [, Icon] = ICONS[index];
  return <Icon {...props} />;
}

/** A deterministic cover: gradient + pattern + topic icon, the same for a course every time. */
export default function CourseThumb({
  id,
  className,
  size = "md",
}: {
  id: string;
  className?: string;
  size?: "md" | "lg";
}) {
  const h = hash(id);
  const [from, to] = PALETTES[h % PALETTES.length];
  const angle = 110 + (h % 70);

  return (
    <div
      aria-hidden
      className={cx("relative overflow-hidden", className)}
      style={{ backgroundImage: `linear-gradient(${angle}deg, ${from}, ${to})` }}
    >
      <svg className="absolute inset-0 h-full w-full opacity-25" preserveAspectRatio="none">
        <defs>
          <pattern id={`dots-${id}-${size}`} width="18" height="18" patternUnits="userSpaceOnUse">
            <circle cx="2" cy="2" r="1.4" fill="white" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill={`url(#dots-${id}-${size})`} />
      </svg>
      <div className="absolute -right-6 -bottom-8 h-32 w-32 rounded-full bg-white/15" />
      <div className="absolute right-10 -top-10 h-24 w-24 rounded-full bg-white/10" />
      <div className="absolute inset-0 flex items-center justify-center">
        <span
          className={cx(
            "flex items-center justify-center rounded-2xl bg-white/20 text-white ring-1 ring-white/40 backdrop-blur-[2px]",
            size === "lg" ? "h-20 w-20" : "h-14 w-14",
          )}
        >
          <TopicIcon id={id} className={size === "lg" ? "h-10 w-10" : "h-7 w-7"} />
        </span>
      </div>
    </div>
  );
}

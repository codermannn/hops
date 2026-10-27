/**
 * The reading order, derived once from the generated lesson meta (written in reading order by
 * sync-content.mjs). Everything that needs "which lesson is next / how many in this act" reads it
 * here, so the sidebar, the position counter, the act-boundary card and Resume cannot disagree.
 */
import META from './lesson-meta.generated.json';
import ACTS from '../data/acts.json';

const lessonKeys = Object.keys(META).filter((k) =>
  /^\/(orientation|act-\d+|capstone)\/.+\/$/.test(k),
);

export const ACT_SLUGS: string[] = ACTS.map((a) => a.slug);

/** Lesson paths of one act, in reading order, without its overview page. */
export function lessonsOf(slug: string): string[] {
  return lessonKeys.filter((k) => k.startsWith(`/${slug}/`));
}

export function minutesOf(path: string): number {
  return (META as Record<string, { minutes: number }>)[path]?.minutes ?? 0;
}

/** Every lesson of the course in reading order. */
export function allLessons(): string[] {
  return ACT_SLUGS.flatMap(lessonsOf).concat(lessonsOf('capstone'));
}

export function actFor(path: string): { slug: string; label: string } | undefined {
  const slug = path.split('/').filter(Boolean)[0];
  return ACTS.find((a) => a.slug === slug);
}

/** "Lesson 3 of 24" for a lesson page, or null on an overview or non-course page. */
export function position(path: string): { n: number; of: number } | null {
  const slug = path.split('/').filter(Boolean)[0];
  if (!slug) return null;
  const list = lessonsOf(slug);
  const i = list.indexOf(path);
  return i < 0 ? null : { n: i + 1, of: list.length };
}

/** The act that follows this lesson's act, when this is the act's last lesson. */
export function nextActIfLast(
  path: string,
): { slug: string; label: string; lessons: number; minutes: number } | null {
  const slug = path.split('/').filter(Boolean)[0];
  const list = slug ? lessonsOf(slug) : [];
  if (!slug || list[list.length - 1] !== path) return null;
  const next = ACTS[ACT_SLUGS.indexOf(slug) + 1];
  if (!next) return null;
  const lessons = lessonsOf(next.slug);
  return {
    slug: next.slug,
    label: next.label,
    lessons: lessons.length,
    minutes: lessons.reduce((t, l) => t + minutesOf(l), 0),
  };
}

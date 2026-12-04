/**
 * Lightweight reading-time estimator. We avoid the full `reading-time` package
 * here because the post body is consumed via Astro's `render()` and we have
 * a numeric word count already.
 *
 * CJK text has no spaces, so counting whitespace-separated tokens massively
 * underestimates Chinese articles. Count Han characters separately and use a
 * character-based reading speed; mixed text adds both components.
 */

const LATIN_WORDS_PER_MINUTE = 220;
const CJK_CHARS_PER_MINUTE = 400;

export interface ReadingTime {
  /** Whole minutes, minimum 1. */
  minutes: number;
  /** Latin words plus CJK characters. */
  words: number;
}

export function readingTime(text: string): ReadingTime {
  const stripped = text
    .replace(/```[\s\S]*?```/g, ' ') // strip fenced code
    .replace(/<[^>]+>/g, ' ') // strip html
    .replace(/\s+/g, ' ')
    .trim();

  const cjkChars = stripped.match(/\p{Script=Han}/gu)?.length ?? 0;
  const latinWords = stripped
    .replace(/\p{Script=Han}/gu, ' ')
    .split(/\s+/)
    .filter((token) => /[\p{L}\p{N}]/u.test(token)).length;

  return {
    words: cjkChars + latinWords,
    minutes: Math.max(
      1,
      Math.ceil(cjkChars / CJK_CHARS_PER_MINUTE + latinWords / LATIN_WORDS_PER_MINUTE),
    ),
  };
}

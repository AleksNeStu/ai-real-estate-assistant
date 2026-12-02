import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

/**
 * The type scale of the design (DESIGN.md §3) as tailwind-merge has to know
 * it. Without this, `text-annot` and `text-success` look like two colours to
 * the merger, and `cn()` silently drops one of them - the size or the tone.
 */
export const TYPE_SCALE = [
  "display",
  "hero",
  "section",
  "title",
  "h3",
  "lede",
  "body",
  "app",
  "label",
  "annot",
  "micro",
] as const;

const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      "font-size": [{ text: [...TYPE_SCALE] }],
      "max-w": [{ "max-w": ["page", "app", "read"] }],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

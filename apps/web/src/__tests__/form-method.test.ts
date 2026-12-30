/** @jest-environment node */
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const ROOT = join(__dirname, '..');

/**
 * A form sends itself when somebody presses the button before the page's scripts run. Without a method that is a GET, and every field
 * with a `name` stands in the address: in the browser's history and in every log on the way. The sign-in form did it with the password.
 * With `method="post"` the page simply opens again.
 */
function openingTags(source: string): string[] {
  return [...source.matchAll(/<form\b/g)].map((match) => {
    const start = match.index ?? 0;
    let depth = 0;
    let end = start;
    while (end < source.length && !(source[end] === '>' && depth === 0)) {
      if (source[end] === '{') depth++;
      if (source[end] === '}') depth--;
      end++;
    }
    return source.slice(start, end);
  });
}

it('a form handled by a script never falls back to GET', () => {
  const files = readdirSync(ROOT, { recursive: true, encoding: 'utf8' })
    .map((file) => file.replaceAll('\\', '/'))
    .filter((file) => file.endsWith('.tsx') && !/__tests__|\.test\./.test(file));
  expect(files.length).toBeGreaterThan(50);
  const leaking = files.filter((file) =>
    openingTags(readFileSync(join(ROOT, file), 'utf8')).some(
      (tag) => tag.includes('onSubmit') && !/\b(method|action)=/.test(tag),
    ),
  );
  expect(leaking).toEqual([]);
});

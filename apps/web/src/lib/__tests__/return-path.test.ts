import { returnPath } from '../return-path';

describe('the page a sign-in goes back to', () => {
  it.each(['/en/workspace', '/pl/workspace/shortlists/42?tab=1#top'])('is %s', (path) => {
    expect(returnPath(path)).toBe(path);
  });

  it.each([
    null,
    '',
    'workspace',
    'https://evil.example/en/workspace',
    '//evil.example',
    '/\\evil.example',
    '/\t/evil.example',
    '/.//evil.example',
    '/en/..//evil.example',
    'javascript:alert(1)',
    'https://[',
  ])('is never another site: %p', (path) => {
    expect(returnPath(path)).toBeNull();
  });
});

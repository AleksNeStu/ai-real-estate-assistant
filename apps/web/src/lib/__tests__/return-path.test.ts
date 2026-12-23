import { keepReturnPath, returnPath, takeReturnPath } from '../return-path';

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

describe('the page kept for the way through another sign-in', () => {
  it('is handed out once', () => {
    keepReturnPath('/en/workspace/join/secret');

    expect(takeReturnPath()).toBe('/en/workspace/join/secret');
    expect(takeReturnPath()).toBeNull();
  });

  it('is forgotten when the next sign-in starts from nowhere', () => {
    keepReturnPath('/en/workspace');
    keepReturnPath(null);

    expect(takeReturnPath()).toBeNull();
  });

  it('is never another site, whatever was put there', () => {
    keepReturnPath('https://evil.example');
    expect(takeReturnPath()).toBeNull();

    sessionStorage.setItem('return-path', '//evil.example');
    expect(takeReturnPath()).toBeNull();
  });

  it('is missing where the browser keeps nothing', () => {
    const refuses = jest.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('no storage');
    });

    expect(() => keepReturnPath('/en/workspace')).not.toThrow();
    refuses.mockRestore();
    expect(takeReturnPath()).toBeNull();
  });
});

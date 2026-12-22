import { chooseTheme, currentTheme, parseTheme, THEME_COLOR, THEME_SCRIPT } from '../theme';

function runHeadScript() {
  // The browser runs it the way the server prints it: as an inline script.
  const script = document.createElement('script');
  script.textContent = THEME_SCRIPT;
  document.head.append(script);
}

describe('the theme', () => {
  beforeEach(() => {
    document.cookie = 'theme=; path=/; max-age=0';
    window.localStorage.clear();
    document.documentElement.className = '';
    document.head.innerHTML =
      '<meta name="theme-color" content="x"><meta name="theme-color" content="x">';
  });

  it('is dark for a visitor who has not chosen, whatever the system says', () => {
    expect(parseTheme(undefined)).toBe('dark');
    expect(parseTheme('purple')).toBe('dark');
    runHeadScript();
    expect(currentTheme()).toBe('dark');
  });

  it('is the one chosen, in a cookie the server can read', () => {
    chooseTheme('light');
    expect(currentTheme()).toBe('light');
    expect(document.cookie).toContain('theme=light');
    document.documentElement.className = 'dark';
    runHeadScript();
    expect(currentTheme()).toBe('light');
  });

  it('carries over a choice an earlier visit left in localStorage', () => {
    window.localStorage.setItem('theme', 'light');
    runHeadScript();
    expect(currentTheme()).toBe('light');
    expect(document.cookie).toContain('theme=light');
  });

  it('keeps the browser chrome on the colour of the page', () => {
    chooseTheme('light');
    const colours = [...document.querySelectorAll('meta[name="theme-color"]')].map((meta) =>
      meta.getAttribute('content')
    );
    expect(colours).toEqual([THEME_COLOR.light, THEME_COLOR.light]);
  });
});

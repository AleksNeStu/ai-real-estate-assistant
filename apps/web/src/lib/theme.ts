import { THEME_COLOR } from './palette';

/**
 * The theme: dark until the visitor chooses (DESIGN.md A4).
 *
 * The choice is a cookie, so the server renders the right theme on `<html>`
 * and the first paint is already the visitor's. `localStorage` is where the
 * choice used to live; the head script carries an old one over.
 */
export type Theme = 'dark' | 'light';
export { THEME_COLOR };

export const THEME_COOKIE = 'theme';
export const DEFAULT_THEME: Theme = 'dark';
const ONE_YEAR = 60 * 60 * 24 * 365;


export function parseTheme(value: string | undefined | null): Theme {
  return value === 'light' || value === 'dark' ? value : DEFAULT_THEME;
}

/** The theme on the page right now. */
export function currentTheme(): Theme {
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
}

/** Applies a theme and remembers it. */
export function chooseTheme(theme: Theme): void {
  document.documentElement.classList.toggle('dark', theme === 'dark');
  document
    .querySelectorAll('meta[name="theme-color"]')
    .forEach((meta) => meta.setAttribute('content', THEME_COLOR[theme]));
  document.cookie = `${THEME_COOKIE}=${theme}; path=/; max-age=${ONE_YEAR}; samesite=lax`;
  try {
    window.localStorage.setItem(THEME_COOKIE, theme);
  } catch {
    // The cookie is the record; a browser without storage loses nothing.
  }
}

/**
 * The head script. It runs before the first paint: it marks that scripts run
 * (the landing's reveal hangs off that class) and settles the theme from the
 * cookie, or from the choice an earlier visit left in localStorage.
 */
export const THEME_SCRIPT = `(function(){var d=document.documentElement;d.classList.add('js-reveal');try{var m=document.cookie.match(/(?:^|; )${THEME_COOKIE}=(dark|light)/);var t=m&&m[1];if(!t){t=localStorage.getItem('${THEME_COOKIE}');if(t==='light'||t==='dark'){document.cookie='${THEME_COOKIE}='+t+'; path=/; max-age=${ONE_YEAR}; samesite=lax'}else{t='${DEFAULT_THEME}'}}d.classList.toggle('dark',t==='dark')}catch(e){d.classList.add('dark')}})();`;

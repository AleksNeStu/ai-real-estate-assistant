'use client';

import { useEffect } from 'react';

import { reloadForNewBuild } from '@/lib/stale-build';

/**
 * The last page: the root layout itself failed, so there is no catalogue, no
 * style sheet and no component to rely on. Everything it needs is in here.
 */
const WORDS = {
  en: ['This page could not be shown.', 'Load it again. If it stays, come back in a few minutes.', 'Load again', 'Home page'],
  pl: ['Nie udało się wyświetlić strony.', 'Wczytaj ją ponownie. Jeśli to nie pomoże, wróć za kilka minut.', 'Wczytaj ponownie', 'Strona główna'],
  ru: ['Не удалось показать страницу.', 'Загрузите её ещё раз. Если не поможет, вернитесь через несколько минут.', 'Загрузить ещё раз', 'Главная'],
} as const;

export default function GlobalError({ error }: { error: Error & { digest?: string } }) {
  useEffect(() => {
    reloadForNewBuild(error);
  }, [error]);

  const asked = typeof window === 'undefined' ? '' : window.location.pathname.split('/')[1];
  const language = asked === 'pl' || asked === 'ru' ? asked : 'en';
  const [title, text, again, home] = WORDS[language];

  return (
    <html lang={language}>
      <body
        style={{
          fontFamily: 'system-ui, sans-serif',
          maxWidth: '32rem',
          margin: '20vh auto 0',
          padding: '0 1.5rem',
          colorScheme: 'light dark',
        }}
      >
        <title>{title}</title>
        <h1 style={{ fontSize: '1.5rem' }}>{title}</h1>
        <p>{text}</p>
        {error.digest && <p style={{ fontFamily: 'monospace' }}>{error.digest}</p>}
        <p>
          <button type="button" onClick={() => window.location.reload()}>
            {again}
          </button>{' '}
          {/* A full load: the router may be the part that broke. */}
          <a href="/">{home}</a>
        </p>
      </body>
    </html>
  );
}

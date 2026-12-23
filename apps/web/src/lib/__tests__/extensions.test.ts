import { extensions } from '@/extensions';

/** What a distribution adds is read in every place this file names. */
jest.mock('@/extensions', () => ({
  extensions: {
    nav: {
      main: [{ href: '/billing', label: 'plus.billing' }],
      more: [{ href: '/plans', label: 'plus.plans' }],
      workspace: [{ href: '/billing/seats', label: 'plus.seats' }],
    },
    publicRoutes: ['/plans'],
    accountRoutes: ['/billing'],
    sitemap: ['/plans'],
    messages: jest.fn(async (locale: string) => ({
      plus: { billing: `Billing (${locale})` },
      common: { save: 'not allowed' },
    })),
  },
}));

it('puts the added links after the application links', async () => {
  const { MAIN_LINKS, MORE_LINKS, WORKSPACE_LINKS } = await import('../nav');

  expect(MAIN_LINKS[0].href).toBe('/search');
  expect(MAIN_LINKS.at(-1)).toEqual({ href: '/billing', label: 'plus.billing' });
  expect(MORE_LINKS.at(-1)?.href).toBe('/plans');
  expect(WORKSPACE_LINKS.at(-1)?.href).toBe('/billing/seats');
});

it('knows who may open an added page', async () => {
  const { classifyRoute } = await import('../public-routes');

  expect(classifyRoute('/plans')).toBe('public');
  expect(classifyRoute('/billing/history')).toBe('account');
  expect(classifyRoute('/something-else')).toBe('unknown');
});

it('adds words and never replaces one', async () => {
  const { catalogueFor } = await import('../../i18n/catalogue');

  const polish = (await catalogueFor('pl')) as Record<string, Record<string, string>>;

  expect(extensions.messages).toHaveBeenCalledWith('pl');
  expect(polish.plus.billing).toBe('Billing (pl)');
  expect(polish.common.save).toBe('Zapisz');
});

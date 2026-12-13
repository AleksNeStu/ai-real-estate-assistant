'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link, usePathname } from '@/i18n/navigation';
import { cn } from '@/lib/utils';
import { GitHubStarButton } from '@/components/shell/github-star-button';
import { BuildCommit } from '@/components/layout/build-metadata';
import { APP_SLOTS } from '@/lib/utm';
import { Button, buttonVariants } from '@/components/ui/button';
import { LanguageSwitcher } from '@/components/ui/language-switcher';
import { UserMenu } from '@/components/auth/UserMenu';
import { InstallButton } from '@/components/pwa/install-button';

const THEME_STORAGE_KEY = 'theme';

/**
 * The mark of the product: a rounded plate, a chevron and a dot.
 *
 * The colours come from the current theme (`currentColor` for the plate, the
 * page background for the cut-out), so the mark inverts with the dark theme
 * without a second asset.
 */
function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 512 512"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <rect width="512" height="512" rx="112" fill="currentColor" />
      <path
        d="M136 296 L256 176 L376 296"
        fill="none"
        stroke="hsl(var(--background))"
        strokeWidth="40"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="256" cy="360" r="36" fill="hsl(var(--background))" />
    </svg>
  );
}

function isActiveRoute(pathname: string, href: string): boolean {
  return pathname === href || (href !== '/' && pathname.startsWith(`${href}/`));
}

/**
 * The top bar of the application.
 *
 * Two variants, one component:
 *
 * - the landing bar (the locale root) carries the five section anchors of
 *   the landing page, the GitHub link and the way into the app;
 * - the app bar carries the seven app links, the "More" menu, the demo pill,
 *   the locale switcher, the theme toggle and the account menu.
 */
export function TopBar() {
  const pathname = usePathname() || '/';
  const t = useTranslations('shell');
  const tNav = useTranslations('nav');
  const [mobileOpen, setMobileOpen] = useState(false);

  const isLanding = pathname === '/';

  const appLinks = [
    { href: '/search', label: t('nav.search') },
    { href: '/chat', label: t('nav.assistant') },
    { href: '/city-overview', label: t('nav.cities') },
    { href: '/analytics', label: t('nav.analytics') },
    { href: '/tools', label: t('nav.tools') },
    { href: '/agents', label: t('nav.agents') },
    { href: '/knowledge', label: t('nav.knowledge') },
  ];

  const moreLinks = [
    { href: '/market-trends', label: t('nav.marketTrends'), route: '/market-trends' },
    { href: '/cma', label: t('nav.cma'), route: '/cma' },
    { href: '/valuation', label: t('nav.valuation'), route: '/valuation' },
    { href: '/showcase', label: t('nav.showcase'), route: '/showcase' },
    { href: '/metrics', label: t('nav.metrics'), route: '/metrics' },
  ];

  const landingLinks = [
    { href: '#features', label: t('landing.features') },
    { href: '#data', label: t('landing.data') },
    { href: '#compare', label: t('landing.compare') },
    { href: '#faq', label: t('landing.faq') },
    { href: '#open', label: t('landing.openSource') },
  ];

  const toggleTheme = () => {
    const isDark = document.documentElement.classList.contains('dark');
    const next = isDark ? 'light' : 'dark';
    window.localStorage.setItem(THEME_STORAGE_KEY, next);
    document.documentElement.classList.toggle('dark', !isDark);
  };

  return (
    <header className="sticky top-0 z-40 h-14 border-b border-border bg-background">
      <div className="mx-auto flex h-full max-w-page items-center gap-7 px-6">
        <Link
          href="/"
          className="flex shrink-0 items-center gap-2.5 text-body font-semibold text-foreground"
        >
          <BrandMark className="text-foreground" />
          <span>{t('brand')}</span>
        </Link>

        {isLanding ? (
          <nav
            aria-label={tNav('mainNavigation')}
            className="hidden items-center gap-5 text-app font-medium lg:flex"
          >
            {landingLinks.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="py-4.25 text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
              >
                {link.label}
              </a>
            ))}
          </nav>
        ) : (
          <nav
            aria-label={tNav('mainNavigation')}
            className="hidden items-center gap-5 text-app font-medium lg:flex"
          >
            {appLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                aria-current={isActiveRoute(pathname, link.href) ? 'page' : undefined}
                className={cn(
                  'py-4.25 whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-ring',
                  isActiveRoute(pathname, link.href)
                    ? 'text-foreground shadow-[inset_0_-2px_0_hsl(var(--foreground))]'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {link.label}
              </Link>
            ))}
            <MoreMenu links={moreLinks} label={t('nav.more')} />
          </nav>
        )}

        <div className="ml-auto flex items-center gap-1.5">
          {/* Which build the deployment is serving, for the viewer who may
              be told: the commit alone, in the bar's own quiet type, and
              nothing at all for an ordinary visitor - the backend publishes
              the build only to a privileged caller. */}
          <BuildCommit className="mr-1" />

          {/* The demo state is said once, by the demo strip under the bar.
              The pill that repeated it here wrapped onto two lines once the
              star button joined the bar. */}
          <GitHubStarButton
            slot={APP_SLOTS.topbarStar}
            medium="app"
            size="compact"
            className="mr-1 hidden md:inline-flex"
          />

          <LanguageSwitcher />

          <InstallButton />

          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label={t('toggleTheme')}
            className="size-8"
          >
            <SunIcon className="hidden dark:block" />
            <MoonIcon className="block dark:hidden" />
          </Button>

          {isLanding ? (
            <>
              <Link
                href="/search"
                className={cn(
                  buttonVariants({ variant: 'outline', size: 'sm' }),
                  'hidden h-8 text-label sm:inline-flex'
                )}
              >
                {t('openApp')}
              </Link>
            </>
          ) : (
            <UserMenu />
          )}

          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() => setMobileOpen((open) => !open)}
            aria-label={t('menu')}
            aria-expanded={mobileOpen}
            className="size-8 lg:hidden"
          >
            <MenuIcon className={cn('transition-transform', mobileOpen && 'rotate-90')} />
          </Button>
        </div>
      </div>

      {mobileOpen && (
        <div
          data-testid="top-bar-menu"
          className="border-b border-border bg-background lg:hidden"
        >
          <div className="mx-auto flex max-w-page flex-col px-6 py-4">
            {isLanding
              ? landingLinks.map((link) => (
                  <a
                    key={link.href}
                    href={link.href}
                    onClick={() => setMobileOpen(false)}
                    className="py-2 text-app font-medium text-muted-foreground"
                  >
                    {link.label}
                  </a>
                ))
              : appLinks.map((link) => (
                  <Link
                    key={link.href}
                    href={link.href}
                    onClick={() => setMobileOpen(false)}
                    className="py-2 text-app font-medium text-muted-foreground"
                  >
                    {link.label}
                  </Link>
                ))}
            {/* The routes of the "More" menu are routes of the application,
                so they belong to the phone menu too - otherwise four of them
                are unreachable below the `lg` breakpoint. */}
            {!isLanding &&
              moreLinks.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center justify-between gap-3 py-2 text-app font-medium text-muted-foreground"
                >
                  <span>{link.label}</span>
                  <span className="font-mono text-annot text-muted-foreground">{link.route}</span>
                </Link>
              ))}
          </div>
        </div>
      )}
    </header>
  );
}

/**
 * The "More" menu of the app bar.
 *
 * Every row carries the route it opens, in the mono face — the route is part
 * of the promise the row makes, so a visitor can see where a link goes before
 * following it.
 */
function MoreMenu({
  links,
  label,
}: {
  links: { href: string; label: string; route: string }[];
  label: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-haspopup="true"
        className="flex items-center gap-1 py-4.25 text-app font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
      >
        {label}
        <ChevronIcon className={cn('size-3 transition-transform', open && 'rotate-180')} />
      </button>

      {open && (
        <div className="absolute left-0 top-7.5 z-50 flex w-55 flex-col rounded-lg border border-border bg-background p-1 shadow-lg">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setOpen(false)}
              className="flex items-center justify-between gap-3 rounded-md px-2.5 py-2 text-app text-foreground transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring"
            >
              <span>{link.label}</span>
              <span className="font-mono text-annot text-muted-foreground">{link.route}</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/* The icons are drawn here so the bar does not pull a whole icon set in. */

function SunIcon({ className }: { className?: string }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
  );
}

function MoonIcon({ className }: { className?: string }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
    </svg>
  );
}

function MenuIcon({ className }: { className?: string }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  );
}

function ChevronIcon({ className }: { className?: string }) {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="m6 9 6 6 6-6" />
    </svg>
  );
}

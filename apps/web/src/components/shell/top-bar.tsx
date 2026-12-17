'use client';

import { useLayoutEffect, useRef, useState } from 'react';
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
 * What the bar sheds, in order, when its content does not fit the page
 * measure.
 *
 * The bar is as wide as the page is (1248px), and what it carries is a
 * budget: the brand, the navigation and the controls on the right. How much
 * the controls take depends on the catalogue ("Zainstaluj aplikację" is half
 * again as wide as "Install app") and on the account (a name beside the
 * avatar), so a breakpoint alone cannot keep a control from being cut off by
 * the edge of the bar - in Polish the sign-in button was cut off on a 1440px
 * screen. The bar therefore measures itself and sheds, in this order: the
 * install label, the star label, then the navigation itself. The styles that
 * carry each state are in `globals.css` ("The top bar").
 */
const BAR_STAGES = [
  { nav: 'shown', install: false, star: false },
  { nav: 'shown', install: true, star: false },
  { nav: 'shown', install: true, star: true },
  { nav: 'menu', install: false, star: false },
  { nav: 'menu', install: true, star: false },
  { nav: 'menu', install: true, star: true },
] as const;

/** What stays when even the smallest state is wider than the bar. */
const SMALLEST_STAGE =
  BAR_STAGES.find((stage) => stage.nav === 'menu') ?? BAR_STAGES[BAR_STAGES.length - 1];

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

  const headerRef = useRef<HTMLElement>(null);
  const barRef = useRef<HTMLDivElement>(null);
  const brandRef = useRef<HTMLAnchorElement>(null);
  const navRef = useRef<HTMLElement>(null);
  const rightRef = useRef<HTMLDivElement>(null);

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

  /**
   * Sheds what the bar has no room for, before the browser paints.
   *
   * The three parts are measured at their natural width and compared with
   * the bar's content box; the first state of `BAR_STAGES` that fits is the
   * one that stays. The observer re-runs it when anything changes the sum:
   * the window, the catalogue, the fonts, the star count, the account, the
   * install offer.
   */
  useLayoutEffect(() => {
    const header = headerRef.current;
    const bar = barRef.current;
    const brand = brandRef.current;
    const nav = navRef.current;
    const right = rightRef.current;
    if (!header || !bar || !brand || !nav || !right) return;

    const apply = (stage: (typeof BAR_STAGES)[number]) => {
      header.dataset.nav = stage.nav;
      if (stage.install) header.dataset.install = 'icon';
      else delete header.dataset.install;
      if (stage.star) header.dataset.star = 'compact';
      else delete header.dataset.star;
    };

    const measure = () => {
      const style = getComputedStyle(bar);
      const content =
        bar.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const gap = parseFloat(style.columnGap) || 0;
      // A hidden navigation measures 0, which is what the states without one
      // need to read: the brand and the controls alone.
      const fits = () =>
        brand.offsetWidth + gap + nav.offsetWidth + gap + right.offsetWidth <= content;

      let chosen: (typeof BAR_STAGES)[number] = SMALLEST_STAGE;
      let fitsAny = false;
      for (const stage of BAR_STAGES) {
        apply(stage);
        if (fits()) {
          chosen = stage;
          fitsAny = true;
          break;
        }
      }
      // Nothing fits: the smallest state is the one that overflows least.
      if (!fitsAny) apply(SMALLEST_STAGE);
      // The menu the visitor opened is the menu of a bar without a
      // navigation; a navigation that fits again closes it.
      if (chosen.nav === 'shown') setMobileOpen((open) => (open ? false : open));
    };

    measure();
    const observer = new ResizeObserver(measure);
    for (const element of [bar, brand, nav, right]) observer.observe(element);
    return () => observer.disconnect();
  }, [isLanding]);

  return (
    <header
      ref={headerRef}
      data-bar=""
      className="sticky top-0 z-40 h-14 border-b border-border bg-background"
    >
      <div
        ref={barRef}
        data-bar-row=""
        className="mx-auto flex h-full max-w-page items-center gap-7 px-6"
      >
        <Link
          ref={brandRef}
          href="/"
          className="flex shrink-0 items-center gap-2.5 text-body font-semibold text-foreground"
        >
          <BrandMark className="text-foreground" />
          <span>{t('brand')}</span>
        </Link>

        {isLanding ? (
          <nav
            ref={navRef}
            data-bar-nav=""
            aria-label={tNav('mainNavigation')}
            className="shrink-0 items-center gap-5 whitespace-nowrap text-app font-medium"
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
            ref={navRef}
            data-bar-nav=""
            aria-label={tNav('mainNavigation')}
            className="shrink-0 items-center gap-5 whitespace-nowrap text-app font-medium"
          >
            {appLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                aria-current={isActiveRoute(pathname, link.href) ? 'page' : undefined}
                className={cn(
                  'py-4.25 whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-ring',
                  isActiveRoute(pathname, link.href)
                    ? 'text-foreground shadow-rule-bottom'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {link.label}
              </Link>
            ))}
            <MoreMenu links={moreLinks} label={t('nav.more')} />
          </nav>
        )}

        {/* The controls. None of them wraps and none of them shrinks: a
            control that does not fit is one the bar sheds. */}
        <div ref={rightRef} className="ml-auto flex shrink-0 items-center gap-1.5 whitespace-nowrap">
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

          {/* A phone has no room for these two: they are in the menu. */}
          <span className="hidden sm:contents">
            <LanguageSwitcher />
          </span>
          <span className="hidden sm:contents">
            <InstallButton />
          </span>

          <ThemeToggle
            label={t('toggleTheme')}
            onToggle={toggleTheme}
            className="hidden size-8 sm:inline-flex"
          />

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
            data-bar-menu=""
            onClick={() => setMobileOpen((open) => !open)}
            aria-label={t('menu')}
            aria-expanded={mobileOpen}
            className="size-8"
          >
            <MenuIcon className={cn('transition-transform', mobileOpen && 'rotate-90')} />
          </Button>
        </div>
      </div>

      {mobileOpen && (
        <div
          data-bar-panel=""
          data-testid="top-bar-menu"
          className="border-b border-border bg-background"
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

            {/* What the bar has no room for on a phone: the language, the
                theme, the install, and the way into the app from the
                landing. */}
            <div className="mt-2 flex items-center gap-2 border-t border-border pt-3 sm:hidden">
              <LanguageSwitcher />
              <ThemeToggle label={t('toggleTheme')} onToggle={toggleTheme} className="size-8" />
            </div>
            <InstallButton className="mt-2 w-full sm:hidden" />
            {isLanding ? (
              <Link
                href="/search"
                onClick={() => setMobileOpen(false)}
                className={cn(
                  buttonVariants({ variant: 'outline', size: 'sm' }),
                  'mt-2 h-8 text-label sm:hidden'
                )}
              >
                {t('openApp')}
              </Link>
            ) : null}
          </div>
        </div>
      )}
    </header>
  );
}

/** The theme toggle, drawn twice: in the bar and in the phone menu. */
function ThemeToggle({
  label,
  onToggle,
  className,
}: {
  label: string;
  onToggle: () => void;
  className?: string;
}) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      onClick={onToggle}
      aria-label={label}
      className={className}
    >
      <SunIcon className="hidden dark:block" />
      <MoonIcon className="block dark:hidden" />
    </Button>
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

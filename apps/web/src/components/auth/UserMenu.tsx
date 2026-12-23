'use client';

import { useState, useRef, useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { useAuth } from '@/contexts/AuthContext';
import { useCapabilities } from '@/hooks/useCapabilities';
import { Button } from '@/components/ui/button';
import { ACCOUNT_LINKS, VISITOR_LINKS, WORKSPACE_LINKS } from '@/lib/nav';
import { isAgent } from '@/lib/roles';
import { cn } from '@/lib/utils';
import { ChevronDown, LogOut } from 'lucide-react';

const LINE_CLASS =
  'flex w-full items-center gap-2 rounded-sm px-3 py-2 text-app transition-colors hover:bg-accent focus-visible:outline-2 focus-visible:outline-ring';

/**
 * The menu of the account: every page that belongs to it, and the way out.
 *
 * It is one menu on a desktop and on a phone, because the bar has no room left
 * for the pages of an agent. A visitor gets the two ways in instead.
 */
export function UserMenu() {
  const { user, isAuthenticated, isLoading, isDemoMode, logout } = useAuth();
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const locale = useLocale();
  const pathname = usePathname() ?? '';
  const t = useTranslations('auth');
  const tAll = useTranslations();
  const { capabilities } = useCapabilities();

  const lines = () => [
    ...(dropdownRef.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []),
  ];

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // The keyboard goes where the eye goes: to the first line of the open menu.
  useEffect(() => {
    if (isOpen) dropdownRef.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
  }, [isOpen]);

  const handleMenuKeyDown = (event: React.KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      const items = lines();
      const now = items.findIndex((item) => item === document.activeElement);
      items.at((now + step) % items.length)?.focus();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      setIsOpen(false);
      triggerRef.current?.focus();
    } else if (event.key === 'Tab') {
      setIsOpen(false);
    }
  };

  const handleLogout = async () => {
    setIsOpen(false);
    await logout();
  };

  // Show loading state
  if (isLoading) {
    return (
      <div className="flex items-center gap-2">
        <div className="h-8 w-20 bg-muted animate-pulse rounded" aria-hidden="true" />
      </div>
    );
  }

  // Not authenticated - show login/register buttons
  if (!isAuthenticated || !user) {
    // A deployment without accounts cannot honour either button: offer none.
    // While the capabilities are still loading the buttons render as before.
    if (capabilities?.auth && capabilities.auth.jwt_enabled === false) {
      return null;
    }
    if (isDemoMode) {
      return (
        <div className="flex items-center gap-2">
          <Link href={`/${locale}/auth/login`}>
            <Button size="sm">{t('signIn')}</Button>
          </Link>
        </div>
      );
    }
    return (
      <div className="flex items-center gap-2">
        <Link href={`/${locale}/auth/login`}>
          <Button variant="ghost" size="sm">
            {t('signIn')}
          </Button>
        </Link>
        {/* Below the sm breakpoint the bar has no room for both: the sign-up
            button pushed the menu button off a 375px screen. The sign-in
            page links to the sign-up one. */}
        <Link href={`/${locale}/auth/register`} className="hidden sm:inline-flex">
          <Button size="sm">{t('signUp')}</Button>
        </Link>
      </div>
    );
  }

  // Authenticated - show user menu
  const initials = user.full_name
    ? user.full_name
        .split(' ')
        .map((n) => n[0])
        .join('')
        .toUpperCase()
        .slice(0, 2)
    : user.email.slice(0, 2).toUpperCase();

  const groups = [
    { name: t('workspace'), links: isAgent(user) ? WORKSPACE_LINKS : VISITOR_LINKS },
    { name: t('profile'), links: ACCOUNT_LINKS },
  ];
  // A page under a page lights up the nearest line: the agency has one of its
  // own, a shortlist does not.
  const here = groups
    .flatMap(({ links }) => links.map(({ href }) => `/${locale}${href}`))
    .filter((address) => pathname === address || pathname.startsWith(`${address}/`))
    .sort((a, b) => b.length - a.length)[0];

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        ref={triggerRef}
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 rounded-full px-3 py-1.5 hover:bg-accent transition-colors focus-visible:outline-2 focus-visible:outline-ring"
        aria-expanded={isOpen}
        aria-haspopup="true"
        // The name carries what the button shows - the avatar's initials and
        // the account's name - because a name that leaves the visible text
        // out is a name a reader cannot match to the screen.
        aria-label={`${t('userMenu', { defaultValue: 'User menu' })}: ${initials} ${
          user.full_name || user.email.split('@')[0]
        }`}
      >
        <div
          className="flex items-center justify-center h-8 w-8 rounded-full bg-primary text-primary-foreground text-app font-medium"
          aria-hidden="true"
        >
          {initials}
        </div>
        {/* The space is real: the initials and the name are two words, and
            without the space between them the button reads as one long
            word - to a screen reader and to the rule that says a name must
            carry the text the reader sees. The space is collapsed by the
            rendering, so the pill looks the way it always looked. */}
        <span className="hidden sm:block text-app font-medium max-w-24 truncate">
          {' '}
          {user.full_name || user.email.split('@')[0]}
        </span>
        <ChevronDown className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
      </button>

      {isOpen && (
        <div
          // A menu taller than the screen of a phone scrolls in itself.
          className="absolute right-0 z-50 mt-2 max-h-[calc(100dvh-var(--topbar-h))] w-56 overflow-y-auto rounded-md border bg-popover shadow-lg"
          role="menu"
          tabIndex={-1}
          aria-label={t('userMenu', { defaultValue: 'User menu' })}
          onKeyDown={handleMenuKeyDown}
        >
          <div className="p-3 border-b">
            <p className="text-app font-medium">{user.full_name || t('user')}</p>
            <p className="text-annot text-muted-foreground truncate">{user.email}</p>
          </div>
          {groups.map(({ name, links }, position) => (
            <div
              key={name}
              className={cn('p-1', position > 0 && 'border-t')}
              role="group"
              aria-label={name}
            >
              {links.map(({ href, label }) => {
                const address = `/${locale}${href}`;
                return (
                  <Link
                    key={href}
                    href={address}
                    onClick={() => setIsOpen(false)}
                    className={cn(LINE_CLASS, address === here && 'font-medium')}
                    aria-current={address === here ? 'page' : undefined}
                    role="menuitem"
                  >
                    {tAll(label)}
                  </Link>
                );
              })}
            </div>
          ))}
          <div className="p-1 border-t" role="group">
            <button
              type="button"
              onClick={handleLogout}
              className={cn(LINE_CLASS, 'text-destructive')}
              role="menuitem"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              {t('signOut')}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

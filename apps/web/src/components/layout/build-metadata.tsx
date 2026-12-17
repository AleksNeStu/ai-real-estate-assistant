'use client';

import { useLocale, useTranslations } from 'next-intl';

import { useCapabilities } from '@/hooks/useCapabilities';
import { cn } from '@/lib/utils';

/**
 * Which build this deployment is running.
 *
 * A caller on the deployment's privileged list sees the commit, the moment
 * the images were built and the run that rolled them onto the server. The
 * backend publishes those to nobody else, so this component has nothing to
 * show for an ordinary visitor - and it shows nothing at all, rather than an
 * empty row.
 *
 * The house style for a build stamp: mono, small, quiet, and everything that
 * names something is a link.
 */
/** A build moment as a person reads it: the visitor's language, UTC, no seconds. */
function formatBuiltAt(value: string, locale: string): string {
  const moment = new Date(value);
  if (Number.isNaN(moment.getTime())) return value;
  try {
    return new Intl.DateTimeFormat(locale, {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: 'UTC',
      timeZoneName: 'short',
    }).format(moment);
  } catch {
    return value;
  }
}

/**
 * The commit alone - the header's half of the stamp.
 *
 * The footer keeps the full stamp (when the images were built, which run
 * rolled them out); the header carries the one fact a reader glances for:
 * the commit the deployment is serving. It renders nothing for an ordinary
 * visitor - the backend publishes the build only to a privileged caller -
 * and it disappears below the `md` breakpoint, where the bar has no room
 * for it.
 *
 * A build that does not know its repository has no commit link, and a
 * guessed link is a dead link: the value is then plain text.
 */
export function BuildCommit({ className }: { className?: string }) {
  const { capabilities } = useCapabilities();
  const build = capabilities?.build;

  if (!build?.sha) {
    return null;
  }

  const sha = build.sha.slice(0, 7);
  const classes = cn(
    'hidden min-h-11 items-center font-mono text-annot text-muted-foreground md:inline-flex',
    className
  );

  if (!build.commit_url) {
    return <span className={classes}>{sha}</span>;
  }

  return (
    <a
      href={build.commit_url}
      target="_blank"
      rel="noreferrer"
      className={cn(
        classes,
        'underline underline-offset-4 hover:text-foreground hover:no-underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current'
      )}
    >
      {sha}
    </a>
  );
}

export function BuildMetadata() {
  const t = useTranslations('build');
  const locale = useLocale();
  const { capabilities } = useCapabilities();
  const build = capabilities?.build;

  if (!build) {
    return null;
  }

  const fields: { label: string; value: string; href?: string }[] = [];
  if (build.built_at) {
    fields.push({ label: t('builtAt'), value: formatBuiltAt(build.built_at, locale) });
  }
  if (build.deploy_run_id) {
    fields.push({ label: t('deployRun'), value: build.deploy_run_id, href: build.deploy_url });
  }
  if (build.sha) {
    // The short SHA: the full 40 characters pushed the stamp past the edge
    // of a 320px viewport. The link still carries the full commit.
    fields.push({ label: t('commit'), value: build.sha.slice(0, 7), href: build.commit_url });
  }

  if (fields.length === 0) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-annot text-muted-foreground">
      {fields.map((field) => (
        <span key={field.label} className="inline-flex items-center gap-1">
          <span>{field.label}</span>
          {field.href ? (
            <a
              href={field.href}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center text-foreground underline underline-offset-4 hover:no-underline"
            >
              {field.value}
            </a>
          ) : (
            <span>{field.value}</span>
          )}
        </span>
      ))}
    </div>
  );
}

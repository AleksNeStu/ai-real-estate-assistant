import type { ReactNode } from 'react';

import type { LegalDocument } from '@/lib/legal';
import { pageShellClass } from '@/components/ui/page-shell';

/**
 * The renderer of a legal document.
 *
 * One renderer for both pages: a privacy policy and a set of terms are the
 * same shape of thing - a title, a date, and a handful of sections - and a
 * second renderer would be a second place where the two could drift apart.
 */
export function LegalDocumentView({
  document,
  children,
}: {
  document: LegalDocument;
  /** Extra content under the title (a link to the other document, say). */
  children?: ReactNode;
}) {
  return (
    <div className={pageShellClass('read', true)}>
      {/* The page frame is the read measure, but the prose inside it is the
          prose measure: at the frame width a line of body text runs past 100
          characters, and a reader loses their place on the way back to the
          start. Every other page in the app measures its text the same way. */}
      <div className="max-w-legal">
        <header className="space-y-2 border-b border-border pb-6">
          <h1 className="text-title font-semibold text-foreground">{document.title}</h1>
          <p className="text-annot text-muted-foreground">
            {document.updatedLabel ?? 'Last changed'} {document.updated}
          </p>
          {children}
        </header>

        <div className="space-y-8 py-8">
          {document.sections.map((section) => (
            <section key={section.heading} id={section.id} className="scroll-mt-20 space-y-3">
              <h2 className="text-h3 font-semibold text-foreground">{section.heading}</h2>
              {section.paragraphs.map((paragraph) => (
                <p key={paragraph} className="text-body text-muted-foreground">
                  {paragraph}
                </p>
              ))}
              {section.points ? (
                <ul className="list-disc space-y-1 pl-5 text-body text-muted-foreground">
                  {section.points.map((point) => (
                    <li key={point}>
                      {point.startsWith('http') ? (
                        <a
                          href={point}
                          className="text-primary underline underline-offset-4"
                          rel="noreferrer noopener"
                          target="_blank"
                        >
                          {point}
                        </a>
                      ) : (
                        point
                      )}
                    </li>
                  ))}
                </ul>
              ) : null}
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}

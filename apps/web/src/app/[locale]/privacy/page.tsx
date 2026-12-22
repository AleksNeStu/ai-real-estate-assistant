import type { Metadata } from 'next';

import { LegalDocumentView } from '@/components/legal/legal-document';
import { PRIVACY, privacyDocument } from '@/lib/legal';
import { pageMetadata } from '@/lib/metadata';

/**
 * /<locale>/privacy — the privacy policy of the deployment.
 *
 * The consent screen of the Google sign-in asks for a privacy policy and a
 * terms of service before the app can be published to the public; this is
 * the first of the two.
 *
 * The text is English on purpose - see the note in `@/lib/legal`. The page
 * carries its own title and description (the catalogue does not translate a
 * legal document), and the canonical plus the hreflang map, so the page
 * claims one URL in every language instead of one per language.
 *
 * THE PAGE IS RENDERED PER REQUEST, on purpose: the document names the
 * operator of the deployment, and the operator is read from the runtime
 * environment. A page built once would carry the identity of the machine
 * that built it.
 */
export const dynamic = 'force-dynamic';
export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  return {
    title: PRIVACY.title,
    description: PRIVACY.description,
    ...pageMetadata(locale, '/privacy'),
  };
}

export default async function PrivacyPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  const document = privacyDocument();

  return (
    <LegalDocumentView document={document}>
      <p className="text-app text-muted-foreground">
        The terms of use are on the{' '}
        <a
          href={`/${locale}/terms`}
          className="text-primary underline underline-offset-4"
        >
          terms of use page
        </a>
        .
      </p>
    </LegalDocumentView>
  );
}

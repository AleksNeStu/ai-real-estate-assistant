/**
 * The legal pages of the deployment.
 *
 * WHY THE TEXT LIVES HERE AND NOT IN THE MESSAGE CATALOGUE
 *
 * The catalogue carries the interface in ten languages. A legal document is
 * a different thing: it is one text, written once, that the operator can
 * point at, that does not drift between the languages, and that says what
 * the deployment actually does. A translated privacy policy is ten claims
 * about a server that only exists once - and the second translation is the
 * one that will be wrong.
 *
 * So the text is English, on purpose, and it is honest: it names the fields
 * that are stored, where they are stored and who can read them. The pages
 * are reachable at /<locale>/privacy and /<locale>/terms, because the
 * middleware prefixes every path with a locale.
 *
 * The consent screen of the Google sign-in asks for a privacy policy and a
 * terms of service before the app can be published to the public - these are
 * those two pages.
 *
 * THE OPERATOR IS NOT IN THE TEXT EITHER
 *
 * The two documents below name "the operator of the deployment", because the
 * repository is public and anyone may deploy it - one operator's name in the
 * source would be published on every self-hoster's deployment as well. The
 * operator of the deployment that serves the page is read from the runtime
 * environment instead (see `@/lib/operator`) and composed into the document
 * by `privacyDocument()` and `termsDocument()`. A deployment that declares no
 * operator keeps the wording below unchanged.
 */

import { operatorIdentity, operatorPhrase } from '@/lib/operator';

/** One section of a legal document. */
export interface LegalSection {
  /** The anchor of the section, for a link straight to it (`#cookies`). */
  id?: string;
  /** The heading of the section. */
  heading: string;
  /** The paragraphs of the section, in order. */
  paragraphs: string[];
  /** An optional list of points, under the paragraphs. */
  points?: string[];
}

/** A legal document: a title, a description, a date and its sections. */
export interface LegalDocument {
  /** The title of the page - also the title in the browser and in the metadata. */
  title: string;
  /** The one-line description of the page, used in the metadata. */
  description: string;
  /** The date the text was last changed. */
  updated: string;
  /** The words before the date, for a document that is not in English. */
  updatedLabel?: string;
  /** The sections, in the order they are read. */
  sections: LegalSection[];
}

/** The privacy policy of the deployment. */
export const PRIVACY: LegalDocument = {
  title: 'Privacy policy',
  description:
    'What this deployment stores when you sign in, where it stores it, and who can read it.',
  updated: '24 December 2026',
  sections: [
    {
      heading: 'What this site is',
      paragraphs: [
        'This site is the public PropVector AI Demo, an open-source project. It runs the project’s own code on the operator’s server, with a seeded catalogue of listings.',
        'It is free, it is not a commercial offer, and it can be reset, moved or taken down at any time.',
      ],
    },
    {
      heading: 'What is stored when you sign in',
      paragraphs: [
        'If you sign in with Google, Microsoft, GitHub or LinkedIn, the deployment stores the fields the provider hands over: your email address, your name, your profile picture, and a link to the provider account that signed in. If you sign in with a link sent by e-mail, it stores your address. It also stores the session itself - the tokens, the date of the last sign-in, and the address the sign-in came from.',
        'If you do not sign in, no account is created. The server still keeps short-lived request logs, including the address the request came from, for rate limiting and for diagnosing faults.',
      ],
    },
    {
      heading: 'What you create yourself',
      paragraphs: [
        'Favourites, saved searches and uploaded documents are stored against your account, because that is how the site can show them back to you.',
        'The questions you ask the assistant are stored too, with or without an account.',
        'You can also ask questions about documents without an account. Those documents belong to your browser: nobody else can ask about them, and they are deleted after 24 hours.',
      ],
    },
    {
      heading: 'The buyer memory',
      paragraphs: [
        'When you are signed in, the assistant can keep a memory of what you have told it about your search: a budget, areas you ruled out, a feature you need, a listing you liked. It exists so you do not have to repeat yourself on every visit.',
        'The memory belongs to your signed-in account. It is not attached to visitors who are not signed in, and it is not shared between accounts.',
        'The memory is read back into the answers the assistant gives you, so that you do not have to repeat what you said.',
        'It also steers what you are shown: a budget you stated narrows the price range, an area you ruled out and a listing you disliked are not returned at all, and a listing you liked weighs more than the rest.',
        'The memory stays in the same database as the rest of your account data, on the operator’s own infrastructure. When the assistant answers you, the facts that matter for the question travel to the language model with it, as described below.',
      ],
      points: [
        'How long it is kept: a fact is kept for a year after it is recorded, and then it expires and is removed.',
        'How to delete it: the signed-in account can delete the whole memory at any time, through the account endpoint /api/v1/me/buyer-memory, and deleting your account removes it with the account.',
      ],
    },
    {
      heading: 'The language model',
      paragraphs: [
        'The assistant is a language model that somebody else runs. To write an answer, the deployment sends that provider your question, the recent messages of the conversation, the matching listings or passages of your documents, and the remembered facts that matter. It does not send your name, your e-mail address or your account.',
        'On the public demo the provider is MiniMax, and another one answers when it cannot. Under each answer stands the name of the one that wrote it. Do not type into the chat what you would not send to a third party.',
        'You can answer with your own provider key instead. Your browser keeps the key until you close the tab and sends it with each question; the server passes it to the provider you chose and does not store it.',
        'The deployment keeps the conversation, so that the assistant knows what was said before, and the question together with what was understood from it. Both are deleted 30 days after your last message, with or without an account. A conversation held while you are signed in belongs to your account: it is in the copy you download, and it is deleted with the account.',
      ],
    },
    {
      heading: 'Where it is stored',
      paragraphs: [
        'In a database on the server that runs the deployment, on the operator’s own infrastructure. The session cookies are httpOnly: the JavaScript of a page cannot read them.',
      ],
    },
    {
      heading: 'Who can read it',
      paragraphs: [
        'The operator of the deployment can read the account data, because the operator runs the server. Nobody else. The data is not sold, not shared with advertisers, and not used to train models.',
      ],
    },
    {
      heading: 'The sign-in providers',
      paragraphs: [
        'A sign-in with Google, Microsoft, GitHub or LinkedIn is carried out by that provider, under its own privacy policy. The deployment receives only the fields listed above, and it links a provider account to an existing account only when the provider has verified the address.',
      ],
    },
    {
      id: 'cookies',
      heading: 'Cookies',
      paragraphs: [
        'Necessary cookies make the site work and are set without asking. Analytics cookies are set only after you say yes in the cookie banner, and you can change your answer at any time from "Cookie settings" in the footer. A browser that sends Global Privacy Control is treated as a no.',
      ],
      points: [
        'access_token, refresh_token - necessary - your session after you sign in; httpOnly; 15 minutes and 7 days.',
        'csrf_token - necessary - protects the forms against cross-site requests; 15 minutes, renewed with the session.',
        'oauth_state, oauth_code_verifier, oauth_provider - necessary - a sign-in with a provider while it is under way; 10 minutes.',
        'NEXT_LOCALE - necessary - the language you chose; one year.',
        'cookie_consent - necessary - your answer to the cookie banner; 180 days.',
        'knowledge_visitor - necessary - set when you upload a document to ask about without an account; it lets only your browser read that document; httpOnly; 24 hours.',
        'visitor_id - analytics, only with your consent - ties the pages of one visitor together so the studio can see which pages led to a contact; one year.',
        'The error tracker (Sentry) records a masked session replay only with your consent; error reports without a replay carry no personal data.',
        'The theme and the onboarding tour are remembered in your browser (localStorage) and never leave it.',
      ],
    },
    {
      heading: 'How long it is kept',
      paragraphs: [
        'Account data lives as long as the account does, and a conversation with the assistant for 30 days after its last message. The deployment is a demonstration, and its data may be reset at any time - a reset removes the accounts with it.',
      ],
    },
    {
      heading: 'Your choices',
      paragraphs: [
        'In Settings, under Privacy, you can download everything the deployment holds about your account, and you can delete the account. The deletion is immediate and takes your searches, documents, reports and conversations with it. Messages you sent to an agent stay with that agent, and the record of actions stays without your address.',
        'You can sign out, and you can sign in with a different account. The deployment sends no marketing e-mail and runs no newsletter.',
      ],
    },
    {
      heading: 'Contact',
      paragraphs: [
        'Questions about this page belong in the project’s issue tracker, where they are public and answered in the open.',
      ],
      points: ['https://github.com/AleksNeStu/ai-real-estate-assistant/issues'],
    },
  ],
};

/** The terms of use of the deployment. */
export const TERMS: LegalDocument = {
  title: 'Terms of use',
  description:
    'What this demonstration is, what it is not, and the terms under which it is offered.',
  updated: '12 November 2026',
  sections: [
    {
      heading: 'What this is',
      paragraphs: [
        'This site is a public demonstration of an open-source project, offered free of charge and as it is. It is not a commercial service, and it is not a brokerage.',
      ],
    },
    {
      heading: 'Not professional advice',
      paragraphs: [
        'The prices, valuations, market trends and mortgage figures this site produces are modelled estimates computed from its own catalogue. They can be wrong.',
        'Do not use them to decide a transaction, and check anything that matters with a qualified professional.',
      ],
    },
    {
      heading: 'The catalogue',
      paragraphs: [
        'The listings are sample data, modelled on publicly advertised properties. They may be outdated, incomplete or inaccurate, and a listing here is not an offer to buy, sell or rent anything.',
      ],
    },
    {
      heading: 'Accounts',
      paragraphs: [
        'One account per person. The operator may close an account that is used to abuse the deployment or to attack it or other people’s accounts.',
      ],
    },
    {
      heading: 'The buyer memory',
      paragraphs: [
        'If you sign in, the assistant may keep a memory of what you have told it about your search - a budget, areas you ruled out, a feature you need - and use it to answer you. It belongs to your account, it is kept for a year, and you can delete it at any time through your account - the endpoint /api/v1/me/buyer-memory - or by deleting your account.',
        'The memory also steers what you are shown: a budget you stated narrows the price range, an area you ruled out and a listing you disliked are not returned at all, and a listing you liked weighs more than the rest.',
        'The memory is a convenience, not a contract. It does not change what a listing is, what it costs, or what the assistant can be asked to do, and it is not a profile that is sold, shared or used to train a model.',
      ],
    },
    {
      heading: 'Availability',
      paragraphs: [
        'The deployment may be reset, moved, throttled or taken down at any time, without notice and without a commitment to any particular availability.',
      ],
    },
    {
      heading: 'Liability',
      paragraphs: [
        'To the extent the law allows it, the operator is not liable for anything that comes from the use of this demonstration - including decisions made on the basis of what it shows.',
      ],
    },
    {
      heading: 'The code',
      paragraphs: [
        'The project is MIT-licensed and the source is public. The code, its licence and its history are on the project’s repository - the hosted demonstration is a separate, additional thing.',
      ],
    },
    {
      heading: 'Changes',
      paragraphs: [
        'These terms travel with the code: the version that is deployed is the version that applies. They can change with a release.',
      ],
    },
  ],
};

/**
 * The opening words of the privacy policy's "Who can read it" section.
 *
 * A deployment that declares an operator names it here, so the section says
 * WHO can read the data and not only that somebody can.
 */
const WHO_CAN_READ_LEAD = 'The operator of the deployment';

/**
 * The date the terms carry after the operator section was added. The privacy
 * policy was changed later than that, so it keeps its own date.
 */
const OPERATOR_SECTION_DATE = '6 December 2026';

/**
 * Insert a section after another one, by heading.
 *
 * The section lands where a reader expects it: the operator right after the
 * paragraph that already talks about the operator, so the two are read
 * together.
 */
function insertAfter(
  sections: LegalSection[],
  heading: string,
  section: LegalSection
): LegalSection[] {
  const index = sections.findIndex((candidate) => candidate.heading === heading);
  if (index === -1) return [...sections, section];
  const next = [...sections];
  next.splice(index + 1, 0, section);
  return next;
}

/**
 * The privacy policy as this deployment serves it.
 *
 * Two changes to the base text, and only when the deployment declares an
 * operator: the "Who can read it" section names the operator instead of
 * saying "the operator of the deployment", and a section that identifies the
 * operator follows it - the controller identity and the contact details that
 * GDPR Art. 13(1)(a) asks for. The address, the contact address and the
 * data-subject address are the operator's own; the full provider information
 * is a pointer to the operator's imprint.
 */
export function privacyDocument(): LegalDocument {
  const operator = operatorIdentity();
  if (!operator) return PRIVACY;

  const named = PRIVACY.sections.map((section) =>
    section.heading === 'Who can read it'
      ? {
          ...section,
          paragraphs: section.paragraphs.map((paragraph) =>
            paragraph.replace(
              WHO_CAN_READ_LEAD,
              `The operator of this deployment - ${operatorPhrase(operator)} -`
            )
          ),
        }
      : section
  );

  const paragraphs = [
    `This site is run by ${operatorPhrase(operator)}. The operator runs the server, so it is the controller of the personal data this site stores, and it is the one that answers a request about it.`,
  ];
  if (operator.address) {
    paragraphs.push(`Postal address: ${operator.address}.`);
  }
  paragraphs.push(`General contact: ${operator.email}.`);
  if (operator.dsarEmail) {
    paragraphs.push(
      `A request about your data - access, rectification, erasure, restriction, portability or objection - goes to ${operator.dsarEmail}.`
    );
  }

  const points = operator.imprintUrl ? [operator.imprintUrl] : undefined;

  return {
    ...PRIVACY,
    sections: insertAfter(named, 'Who can read it', {
      heading: 'Who runs this deployment',
      paragraphs,
      points,
    }),
  };
}

/**
 * The terms of use as this deployment serves it.
 *
 * The base text has no "who we are" section: a deployment that declares no
 * operator has nobody to name. A deployment that declares one gets the
 * section that the Polish Act on Services Provided by Electronic Means
 * (UŚUDE art. 8) asks for in the rules of the service - who provides it,
 * where, and how to reach it.
 */
export function termsDocument(): LegalDocument {
  const operator = operatorIdentity();
  if (!operator) return TERMS;

  const paragraphs = [
    `This site is run by ${operatorPhrase(operator)}. The operator runs the server and provides this deployment, and these terms are the terms it offers.`,
  ];
  if (operator.address) {
    paragraphs.push(`Postal address: ${operator.address}.`);
  }
  paragraphs.push(`General contact: ${operator.email}.`);
  const points = operator.imprintUrl ? [operator.imprintUrl] : undefined;

  return {
    ...TERMS,
    updated: OPERATOR_SECTION_DATE,
    sections: insertAfter(TERMS.sections, 'What this is', {
      heading: 'Who we are',
      paragraphs,
      points,
    }),
  };
}

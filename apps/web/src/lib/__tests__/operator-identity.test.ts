import { PRIVACY, TERMS, privacyDocument, termsDocument } from '@/lib/legal';
import { operatorIdentity, operatorPhrase } from '@/lib/operator';

/**
 * The operator identity of a deployment.
 *
 * The repository is public and anyone may deploy it, so the operator is not
 * in the source: it is read from the runtime environment and composed into
 * the legal pages. A legal notice that says only "the operator" names nobody
 * (GDPR Art. 13(1)(a) asks for the identity and the contact details of the
 * controller), and a public repository that carried one operator's name would
 * publish it on every self-hoster's deployment too.
 *
 * The fixture is deliberately a made-up operator: the test proves the
 * mechanism, and it does not republish a real address into the repository.
 */
const OPERATOR = {
  name: 'Example Studio',
  person: 'Example Operator',
  address: '1 Example Street, 00-000 Example City, Poland',
  email: 'hello@example.com',
  dsarEmail: 'privacy@example.com',
  imprint: 'https://example.com/legal/imprint.html',
};

const KEYS = [
  'OPERATOR_NAME',
  'OPERATOR_PERSON',
  'OPERATOR_ADDRESS',
  'OPERATOR_EMAIL',
  'OPERATOR_DSAR_EMAIL',
  'OPERATOR_IMPRINT_URL',
] as const;

describe('the operator of a deployment', () => {
  const saved = new Map<string, string | undefined>();

  beforeEach(() => {
    for (const key of KEYS) saved.set(key, process.env[key]);
    for (const key of KEYS) delete process.env[key];
  });

  afterEach(() => {
    for (const key of KEYS) {
      const value = saved.get(key);
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });

  it('is absent when the deployment declares none', () => {
    expect(operatorIdentity()).toBeNull();
  });

  it('is absent when the declaration names nobody to reach', () => {
    // A name with no contact is not a disclosure: there would be nowhere to
    // ask. The postal address is NOT part of that test - a trade name and a
    // contact address are a complete notice on their own.
    process.env.OPERATOR_NAME = OPERATOR.name;

    expect(operatorIdentity()).toBeNull();
  });

  it('is a disclosure without a postal address', () => {
    // A deployment that publishes a trade name and a contact, and no postal
    // address and no natural person, still names its operator - and the
    // notice it gets carries neither.
    process.env.OPERATOR_NAME = OPERATOR.name;
    process.env.OPERATOR_EMAIL = OPERATOR.email;

    const operator = operatorIdentity();

    expect(operator).not.toBeNull();
    expect(operator?.tradeName).toBe(OPERATOR.name);
    expect(operator?.email).toBe(OPERATOR.email);
    expect(operator?.address).toBeUndefined();
    expect(operator?.person).toBeUndefined();
  });

  it('is read from the runtime environment', () => {
    process.env.OPERATOR_NAME = OPERATOR.name;
    process.env.OPERATOR_PERSON = OPERATOR.person;
    process.env.OPERATOR_ADDRESS = OPERATOR.address;
    process.env.OPERATOR_EMAIL = OPERATOR.email;
    process.env.OPERATOR_DSAR_EMAIL = OPERATOR.dsarEmail;
    process.env.OPERATOR_IMPRINT_URL = OPERATOR.imprint;

    const operator = operatorIdentity();

    expect(operator).not.toBeNull();
    expect(operator?.tradeName).toBe(OPERATOR.name);
    expect(operator?.address).toBe(OPERATOR.address);
    expect(operator?.email).toBe(OPERATOR.email);
    expect(operator?.dsarEmail).toBe(OPERATOR.dsarEmail);
    expect(operator?.imprintUrl).toBe(OPERATOR.imprint);
    expect(operatorPhrase(operator!)).toBe(
      `${OPERATOR.name}, operated by ${OPERATOR.person}`,
    );
  });

  it('names the trade name alone when no person is declared', () => {
    process.env.OPERATOR_NAME = OPERATOR.name;
    process.env.OPERATOR_ADDRESS = OPERATOR.address;
    process.env.OPERATOR_EMAIL = OPERATOR.email;

    expect(operatorPhrase(operatorIdentity()!)).toBe(OPERATOR.name);
  });
});

describe('the legal pages of a deployment that names no person and no address', () => {
  const saved = new Map<string, string | undefined>();

  beforeEach(() => {
    for (const key of KEYS) {
      saved.set(key, process.env[key]);
      delete process.env[key];
    }
    process.env.OPERATOR_NAME = OPERATOR.name;
    process.env.OPERATOR_EMAIL = OPERATOR.email;
  });

  afterEach(() => {
    for (const key of KEYS) {
      const value = saved.get(key);
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });

  it('names the operator and the contact, and publishes no address', () => {
    const privacy = privacyDocument();
    const terms = termsDocument();

    const privacySection = privacy.sections.find(
      (candidate) => candidate.heading === 'Who runs this deployment',
    );
    const termsSection = terms.sections.find(
      (candidate) => candidate.heading === 'Who we are',
    );

    for (const section of [privacySection, termsSection]) {
      const text = [...(section?.paragraphs ?? []), ...(section?.points ?? [])].join(' ');
      expect(text).toContain(OPERATOR.name);
      expect(text).toContain(OPERATOR.email);
      expect(text).not.toContain(OPERATOR.address);
      expect(text).not.toContain(OPERATOR.person);
      expect(text).not.toContain('Postal address');
    }
  });
});

describe('the legal pages of a deployment that declares no operator', () => {
  const saved = new Map<string, string | undefined>();

  beforeEach(() => {
    for (const key of KEYS) {
      saved.set(key, process.env[key]);
      delete process.env[key];
    }
  });

  afterEach(() => {
    for (const key of KEYS) {
      const value = saved.get(key);
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });

  it('keeps the deployment-agnostic wording', () => {
    const privacy = privacyDocument();
    const terms = termsDocument();

    expect(privacy.sections.map((section) => section.heading)).toEqual(
      PRIVACY.sections.map((section) => section.heading),
    );
    expect(terms.sections.map((section) => section.heading)).toEqual(
      TERMS.sections.map((section) => section.heading),
    );

    const whoCanRead = privacy.sections.find(
      (section) => section.heading === 'Who can read it',
    );
    expect(whoCanRead?.paragraphs[0]).toContain('The operator of the deployment');
  });
});

describe('the legal pages of a deployment that declares an operator', () => {
  const saved = new Map<string, string | undefined>();

  beforeEach(() => {
    for (const key of KEYS) {
      saved.set(key, process.env[key]);
      delete process.env[key];
    }
    process.env.OPERATOR_NAME = OPERATOR.name;
    process.env.OPERATOR_PERSON = OPERATOR.person;
    process.env.OPERATOR_ADDRESS = OPERATOR.address;
    process.env.OPERATOR_EMAIL = OPERATOR.email;
    process.env.OPERATOR_DSAR_EMAIL = OPERATOR.dsarEmail;
    process.env.OPERATOR_IMPRINT_URL = OPERATOR.imprint;
  });

  afterEach(() => {
    for (const key of KEYS) {
      const value = saved.get(key);
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });

  it('names the operator in the privacy policy, with its address and contacts', () => {
    const privacy = privacyDocument();

    const whoCanRead = privacy.sections.find(
      (section) => section.heading === 'Who can read it',
    );
    expect(whoCanRead?.paragraphs[0]).toContain(OPERATOR.name);
    expect(whoCanRead?.paragraphs[0]).toContain(OPERATOR.person);

    const section = privacy.sections.find(
      (candidate) => candidate.heading === 'Who runs this deployment',
    );
    expect(section).toBeDefined();

    const text = [...(section?.paragraphs ?? []), ...(section?.points ?? [])].join(' ');
    expect(text).toContain(OPERATOR.name);
    expect(text).toContain(OPERATOR.address);
    expect(text).toContain(OPERATOR.email);
    expect(text).toContain(OPERATOR.dsarEmail);
    expect(text).toContain(OPERATOR.imprint);

    // The section sits right after the paragraph that already talks about
    // the operator, so the two are read together.
    const headings = privacy.sections.map((candidate) => candidate.heading);
    expect(headings.indexOf('Who runs this deployment')).toBe(
      headings.indexOf('Who can read it') + 1,
    );
  });

  it('names the operator in the terms, with its address and contacts', () => {
    const terms = termsDocument();

    const section = terms.sections.find(
      (candidate) => candidate.heading === 'Who we are',
    );
    expect(section).toBeDefined();

    const text = [...(section?.paragraphs ?? []), ...(section?.points ?? [])].join(' ');
    expect(text).toContain(OPERATOR.name);
    expect(text).toContain(OPERATOR.address);
    expect(text).toContain(OPERATOR.email);

    const headings = terms.sections.map((candidate) => candidate.heading);
    expect(headings.indexOf('Who we are')).toBe(
      headings.indexOf('What this is') + 1,
    );
  });

  it('holds the composed documents to the same discipline as the base ones', () => {
    for (const document of [privacyDocument(), termsDocument()]) {
      expect(document.sections.length).toBeGreaterThan(0);
      for (const section of document.sections) {
        expect(section.paragraphs.length).toBeGreaterThan(0);
        for (const paragraph of section.paragraphs) {
          expect(paragraph.length).toBeGreaterThan(20);
        }
      }
    }
  });

  it('points at the provider information with a link the renderer will make', () => {
    const section = privacyDocument().sections.find(
      (candidate) => candidate.heading === 'Who runs this deployment',
    );

    // The renderer turns a point that starts with http into a link.
    expect(section?.points?.[0]).toMatch(/^https:\/\//);
  });
});

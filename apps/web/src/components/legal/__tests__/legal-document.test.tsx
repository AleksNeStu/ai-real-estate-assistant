import { render, screen } from '@testing-library/react';

import { LegalDocumentView } from '../legal-document';

const DOCUMENT = { title: 'Terms', description: 'x', updated: '2026-01-02', sections: [] };

describe('the date of a legal document', () => {
  it('is labelled in English unless the document says otherwise', () => {
    render(<LegalDocumentView document={DOCUMENT} />);
    expect(screen.getByText('Last changed 2026-01-02')).toBeInTheDocument();
  });

  it('is labelled with the words of the document', () => {
    render(<LegalDocumentView document={{ ...DOCUMENT, updatedLabel: 'Ostatnia zmiana' }} />);
    expect(screen.getByText('Ostatnia zmiana 2026-01-02')).toBeInTheDocument();
  });
});

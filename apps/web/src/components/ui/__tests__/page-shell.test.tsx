import { render, screen } from '@testing-library/react';

import { PAGE_BAND, PageBand, PageShell, pageShellClass } from '../page-shell';

describe('PageShell', () => {
  it('takes its width from the measure and always reaches the bottom of the window', () => {
    render(
      <PageShell measure="app" data-testid="column">
        body
      </PageShell>
    );

    const column = screen.getByTestId('column');
    expect(column).toHaveClass('max-w-app', 'mx-auto', 'w-full');
    expect(column.className).toContain('min-h-[calc(100vh-var(--topbar-h))]');
    // A panel page is unpadded: its band and panes keep the gutter.
    expect(column).not.toHaveClass('px-6');
  });

  it('pads a document page with the top bar gutter and the shared rhythm', () => {
    render(
      <PageShell measure="read" padded as="article" data-testid="doc">
        text
      </PageShell>
    );

    const doc = screen.getByTestId('doc');
    expect(doc.tagName).toBe('ARTICLE');
    expect(doc).toHaveClass('max-w-read', 'px-6', 'pt-8', 'pb-16');
  });

  it('lets a page add to the frame without losing it', () => {
    expect(pageShellClass('page', true)).toContain('max-w-page');
    render(
      <PageShell measure="page" className="gap-8" data-testid="col">
        x
      </PageShell>
    );
    expect(screen.getByTestId('col')).toHaveClass('gap-8', 'max-w-page');
  });

  it('draws the band across the top of a panel page', () => {
    render(<PageBand>Title</PageBand>);

    const band = screen.getByText('Title');
    expect(band.className).toBe(PAGE_BAND);
    expect(band).toHaveClass('border-b', 'pt-8');
  });
});

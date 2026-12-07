import { render, screen } from '@testing-library/react';

import { MarkdownMessage, PlainMessage } from '../markdown-message';

/**
 * The answer of the model, in the markdown the model writes it in.
 */
const ANSWER = [
  '### Matching apartment in Kraków',
  '',
  '**Address:** ul. Kanonicka 21, Kazimierz',
  '',
  '- **Price:** 432,000 PLN',
  '- [Kraków on the map](https://www.openstreetmap.org/)',
].join('\n');

/** The window a hostile answer would try to write to. */
function pwned(): boolean | undefined {
  return (window as unknown as { __markdownPwned?: boolean }).__markdownPwned;
}

describe('MarkdownMessage', () => {
  it('draws the heading, the strong run, the list and the link', () => {
    render(<MarkdownMessage>{ANSWER}</MarkdownMessage>);

    expect(
      screen.getByRole('heading', { name: 'Matching apartment in Kraków' })
    ).toBeInTheDocument();
    expect(screen.getByText('Address:').tagName).toBe('STRONG');
    expect(screen.getByText('Price:').tagName).toBe('STRONG');
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(screen.getByRole('link', { name: 'Kraków on the map' })).toHaveAttribute(
      'href',
      'https://www.openstreetmap.org/'
    );
  });

  it('shows the elements, not the markers', () => {
    const { container } = render(<MarkdownMessage>{ANSWER}</MarkdownMessage>);

    expect(container.textContent).not.toContain('###');
    expect(container.textContent).not.toContain('**');
    expect(container.textContent).not.toContain('](');
  });

  it('opens a link safely', () => {
    render(<MarkdownMessage>{ANSWER}</MarkdownMessage>);

    const link = screen.getByRole('link', { name: 'Kraków on the map' });
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('draws the first heading of the answer as a section of the page', () => {
    render(<MarkdownMessage>{ANSWER}</MarkdownMessage>);

    expect(screen.getByRole('heading', { level: 2 })).toBeInTheDocument();
  });

  it('renders a script in the answer as text, never as markup', () => {
    const hostile = [
      'Here is the flat.',
      '',
      '<script>window.__markdownPwned = true;</script>',
      '',
      '<img src="x" onerror="window.__markdownPwned = true">',
    ].join('\n');

    const { container } = render(<MarkdownMessage>{hostile}</MarkdownMessage>);

    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('img')).toBeNull();
    expect(pwned()).toBeUndefined();
    expect(screen.getByText(/<script>/)).toBeInTheDocument();
  });

  it('refuses a link the browser would execute', () => {
    const hostile = '[Open the door](javascript:window.__markdownPwned=true)';

    const { container } = render(<MarkdownMessage>{hostile}</MarkdownMessage>);

    expect(container.querySelector('a')).toBeNull();
    expect(pwned()).toBeUndefined();
    expect(screen.getByText('Open the door')).toBeInTheDocument();
  });

  it('keeps the answer readable while a code block is still open', () => {
    const streaming = 'Here is the snippet:\n\n```python\nprint("hello")';

    const { container } = render(<MarkdownMessage>{streaming}</MarkdownMessage>);

    expect(screen.getByText('Here is the snippet:')).toBeInTheDocument();
    expect(container.querySelector('pre')).not.toBeNull();
    expect(container.querySelector('code')?.textContent).toContain('print("hello")');
  });
});

describe('MarkdownMessage tables', () => {
  const TABLE = [
    'Here are the listings:',
    '| District | Price | Rooms |',
    '|:---|---:|:--:|',
    '| Kazimierz | 432,000 PLN | 2 |',
    '| Podgórze | 389,500 PLN | 3 |',
  ].join('\n');

  it('draws a pipe table as a table with a header row and body rows', () => {
    render(<MarkdownMessage>{TABLE}</MarkdownMessage>);

    expect(screen.getByText('Here are the listings:').tagName).toBe('P');
    expect(screen.getByRole('table')).toBeInTheDocument();
    expect(screen.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual([
      'District',
      'Price',
      'Rooms',
    ]);
    expect(screen.getAllByRole('row')).toHaveLength(3);
    expect(screen.getByRole('cell', { name: '432,000 PLN' })).toBeInTheDocument();
  });

  it('follows the alignment row and sets figures in mono', () => {
    render(<MarkdownMessage>{TABLE}</MarkdownMessage>);

    expect(screen.getByRole('columnheader', { name: 'District' })).toHaveClass('text-left');
    expect(screen.getByRole('columnheader', { name: 'Price' })).toHaveClass('text-right');
    expect(screen.getByRole('columnheader', { name: 'Rooms' })).toHaveClass('text-center');
    expect(screen.getByRole('cell', { name: '432,000 PLN' })).toHaveClass('font-mono');
    expect(screen.getByRole('cell', { name: 'Kazimierz' })).not.toHaveClass('font-mono');
  });

  it('right-aligns a column of figures when the delimiter row says nothing', () => {
    render(
      <MarkdownMessage>{'| City | Median |\n|---|---|\n| Kraków | 15 200 |'}</MarkdownMessage>
    );

    expect(screen.getByRole('cell', { name: '15 200' })).toHaveClass('text-right');
    expect(screen.getByRole('cell', { name: 'Kraków' })).toHaveClass('text-left');
  });

  it('keeps a hostile cell as text and refuses an executable link', () => {
    const hostile = [
      '| Name | Link |',
      '|---|---|',
      '| <script>window.__markdownPwned = true</script> | [click](javascript:alert(1)) |',
      '| <img src=x onerror="window.__markdownPwned=true"> | [map](https://example.com/) |',
    ].join('\n');

    const { container } = render(<MarkdownMessage>{hostile}</MarkdownMessage>);

    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('img')).toBeNull();
    expect(pwned()).toBeUndefined();
    expect(screen.queryByRole('link', { name: 'click' })).toBeNull();
    expect(screen.getByText('click')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'map' })).toHaveAttribute(
      'href',
      'https://example.com/'
    );
  });

  it('keeps a pipe inside code or behind an escape in its cell', () => {
    const table = ['| Expression | Note |', '|---|---|', '| `a|b` | x \\| y |'].join('\n');

    const { container } = render(<MarkdownMessage>{table}</MarkdownMessage>);

    expect(screen.getAllByRole('cell')).toHaveLength(2);
    expect(container.querySelector('td code')?.textContent).toBe('a|b');
    expect(screen.getByRole('cell', { name: 'x | y' })).toBeInTheDocument();
  });

  it('pads a short row and drops the extra cells of a long one', () => {
    const table = ['| A | B |', '|---|---|', '| 1 |', '| 2 | 3 | 4 |'].join('\n');

    render(<MarkdownMessage>{table}</MarkdownMessage>);

    expect(screen.getAllByRole('cell')).toHaveLength(4);
    expect(screen.queryByText('4')).toBeNull();
  });

  it('does not crash on a half-streamed table', () => {
    const steps = [
      '| District | Price',
      '| District | Price |\n|--',
      '| District | Price |\n|---|---|',
      '| District | Price |\n|---|---|\n| Kazim',
    ];

    for (const step of steps) {
      const { unmount, container } = render(<MarkdownMessage>{step}</MarkdownMessage>);
      expect(container.textContent).toContain('District');
      unmount();
    }

    const { container } = render(<MarkdownMessage>{steps[0]}</MarkdownMessage>);
    expect(container.querySelector('table')).toBeNull();
  });
});

describe('PlainMessage', () => {
  it('renders the error apology as plain text', () => {
    const apology = 'I apologize, but I encountered an error: <b>boom</b>. Please try again.';

    const { container } = render(<PlainMessage>{apology}</PlainMessage>);

    expect(container.querySelector('b')).toBeNull();
    expect(container.textContent).toBe(apology);
  });
});

import { render, waitFor } from '@testing-library/react';

let mockPath = '/search';
jest.mock('@/i18n/navigation', () => ({ usePathname: () => mockPath }));

import { WebMcpProvider } from '../webmcp-provider';

type Registered = { name: string; signal: AbortSignal };

function withModelContext(refuse = false) {
  const registered: Registered[] = [];
  document.modelContext = {
    registerTool: async (tool, options) => {
      if (refuse) throw new Error('not allowed');
      registered.push({ name: tool.name, signal: options!.signal! });
    },
  };
  return registered;
}

describe('WebMcpProvider', () => {
  afterEach(() => {
    delete document.modelContext;
    mockPath = '/search';
  });

  it('does nothing in a browser without WebMCP', () => {
    expect(() => render(<WebMcpProvider />)).not.toThrow();
  });

  it('offers the tools on a public page and takes them back when it leaves', async () => {
    const registered = withModelContext();
    const { unmount } = render(<WebMcpProvider />);
    await waitFor(() => expect(registered).toHaveLength(5));
    expect(registered.every(({ signal }) => !signal.aborted)).toBe(true);
    unmount();
    expect(registered.every(({ signal }) => signal.aborted)).toBe(true);
  });

  it('takes them back on the way into the account, which is not a page load', async () => {
    const registered = withModelContext();
    const { rerender } = render(<WebMcpProvider />);
    await waitFor(() => expect(registered).toHaveLength(5));
    mockPath = '/settings';
    rerender(<WebMcpProvider />);
    await waitFor(() => expect(registered.every(({ signal }) => signal.aborted)).toBe(true));
    expect(registered).toHaveLength(5);
  });

  it('leaves the page alone when the browser refuses a tool', async () => {
    withModelContext(true);
    expect(() => render(<WebMcpProvider />)).not.toThrow();
  });
});

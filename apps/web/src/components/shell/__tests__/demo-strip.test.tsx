import { render, screen } from '@testing-library/react';

import { DemoStrip } from '../demo-strip';

const mockCapabilities = jest.fn();
jest.mock('@/hooks/useCapabilities', () => ({
  useCapabilities: () => ({ capabilities: mockCapabilities(), loading: false }),
}));

describe('DemoStrip', () => {
  const before = process.env.NEXT_PUBLIC_DEMO_MODE;

  beforeAll(() => {
    process.env.NEXT_PUBLIC_DEMO_MODE = 'true';
    global.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof ResizeObserver;
  });
  afterAll(() => {
    process.env.NEXT_PUBLIC_DEMO_MODE = before;
  });

  it('names the model the studio pays for', () => {
    mockCapabilities.mockReturnValue({ llm: { mode: 'provider' } });
    render(<DemoStrip />);

    expect(screen.getByRole('status')).toHaveTextContent('a model we pay for');
  });

  it('claims no model on a copy that has none', () => {
    mockCapabilities.mockReturnValue({ llm: { mode: 'none' } });
    render(<DemoStrip />);

    expect(screen.getByRole('status')).toHaveTextContent('no AI model yet');
    expect(screen.getByRole('status')).not.toHaveTextContent('we pay for');
  });
});

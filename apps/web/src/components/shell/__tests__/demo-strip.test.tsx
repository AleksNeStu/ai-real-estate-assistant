import { render, screen } from '@testing-library/react';

import { DemoStrip } from '../demo-strip';
import { DeploymentProvider } from '@/lib/deployment';

const mockCapabilities = jest.fn();
jest.mock('@/hooks/useCapabilities', () => ({
  useCapabilities: () => ({ capabilities: mockCapabilities(), loading: false }),
}));

describe('DemoStrip', () => {
  beforeAll(() => {
    global.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof ResizeObserver;
  });

  it('names the model the studio pays for', () => {
    mockCapabilities.mockReturnValue({ llm: { mode: 'provider' } });
    render(
      <DeploymentProvider demo>
        <DemoStrip />
      </DeploymentProvider>
    );

    expect(screen.getByRole('status')).toHaveTextContent('a model we pay for');
  });

  it('is not drawn on a deployment that is not a demo', () => {
    mockCapabilities.mockReturnValue({ llm: { mode: 'provider' } });
    const { container } = render(
      <DeploymentProvider demo={false}>
        <DemoStrip />
      </DeploymentProvider>
    );

    expect(container).toBeEmptyDOMElement();
  });

  it('claims no model on a copy that has none', () => {
    mockCapabilities.mockReturnValue({ llm: { mode: 'none' } });
    render(
      <DeploymentProvider demo>
        <DemoStrip />
      </DeploymentProvider>
    );

    expect(screen.getByRole('status')).toHaveTextContent('no AI model yet');
    expect(screen.getByRole('status')).not.toHaveTextContent('we pay for');
  });
});

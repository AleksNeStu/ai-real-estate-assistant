import { fireEvent, render, screen } from '@testing-library/react';

import { OwnKey } from '../own-key';
import { forgetOwnModelKey, ownModelHeaders, readOwnModelKey } from '@/lib/model-key';

const PROVIDERS = [
  { id: 'mistral', label: 'Mistral AI' },
  { id: 'openai', label: 'OpenAI' },
];
const KEY = 'sk-visitor-0123456789'; // pragma: allowlist secret - a made-up key

describe('OwnKey', () => {
  beforeEach(() => {
    window.localStorage.clear();
    forgetOwnModelKey();
  });

  it('keeps the key in the tab and sends it with the questions', () => {
    const onSaved = jest.fn();
    render(<OwnKey providers={PROVIDERS} onSaved={onSaved} />);

    fireEvent.click(screen.getByTestId('own-key-open'));
    fireEvent.change(screen.getByLabelText('Provider'), { target: { value: 'openai' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: `  ${KEY} ` } });
    fireEvent.click(screen.getByRole('button', { name: 'Use this key' }));

    expect(readOwnModelKey()).toEqual({ provider: 'openai', key: KEY });
    expect(ownModelHeaders()).toEqual({ 'X-Model-Provider': 'openai', 'X-Model-Key': KEY });
    expect(onSaved).toHaveBeenCalledTimes(1);
    // Nothing that outlives the tab, and nothing on the screen.
    expect(window.localStorage).toHaveLength(0);
    expect(document.body.innerHTML).not.toContain(KEY);
    expect(screen.getByTestId('own-key-active')).toHaveTextContent('Your OpenAI key answers');
  });

  it('takes the key away', () => {
    render(<OwnKey providers={PROVIDERS} />);
    fireEvent.click(screen.getByTestId('own-key-open'));
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: KEY } });
    fireEvent.click(screen.getByRole('button', { name: 'Use this key' }));

    fireEvent.click(screen.getByRole('button', { name: 'Remove key' }));

    expect(readOwnModelKey()).toBeNull();
    expect(ownModelHeaders()).toEqual({});
    expect(screen.getByTestId('own-key-open')).toBeInTheDocument();
  });

  it('does not take a key that is too short to be one', () => {
    render(<OwnKey providers={PROVIDERS} />);
    fireEvent.click(screen.getByTestId('own-key-open'));
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'short' } });

    expect(screen.getByRole('button', { name: 'Use this key' })).toBeDisabled();
  });

  it('is not drawn where the deployment has it switched off', () => {
    const { container } = render(<OwnKey providers={[]} />);

    expect(container).toBeEmptyDOMElement();
  });
});

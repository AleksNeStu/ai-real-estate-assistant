import { fireEvent, render, screen } from '@testing-library/react';

import { AUTO_PROVIDER, ProviderPicker, rememberedProvider } from '../provider-picker';
import type { ProviderChoice } from '@/lib/api/capabilities';

const choices: ProviderChoice[] = [
  { id: 'groq', label: 'Groq', region: 'us' },
  { id: 'openrouter', label: 'OpenRouter', region: 'aggregator' },
  { id: 'mistral', label: 'Mistral', region: 'eu' },
];

describe('ProviderPicker', () => {
  afterEach(() => window.localStorage.clear());

  it('is not drawn when the deployment offers one provider or none', () => {
    const { container } = render(
      <ProviderPicker choices={[choices[0]]} value={AUTO_PROVIDER} onChange={jest.fn()} />
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('groups the providers by region, aggregator first, after Auto', () => {
    render(<ProviderPicker choices={choices} value={AUTO_PROVIDER} onChange={jest.fn()} />);
    const select = screen.getByTestId('chat-provider');
    const groups = Array.from(select.querySelectorAll('optgroup')).map((g) => g.label);
    expect(groups).toEqual(['Aggregator', 'EU', 'US']);
    expect((select.querySelector('option') as HTMLOptionElement).value).toBe(AUTO_PROVIDER);
  });

  it('reports the choice and remembers it', () => {
    const onChange = jest.fn();
    const { rerender } = render(
      <ProviderPicker choices={choices} value={AUTO_PROVIDER} onChange={onChange} />
    );
    fireEvent.change(screen.getByTestId('chat-provider'), { target: { value: 'mistral' } });
    expect(onChange).toHaveBeenCalledWith('mistral');

    rerender(<ProviderPicker choices={choices} value="mistral" onChange={onChange} />);
    expect(rememberedProvider(choices)).toBe('mistral');
    expect(rememberedProvider([choices[0]])).toBe(AUTO_PROVIDER);
  });
});

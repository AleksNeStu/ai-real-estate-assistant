import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { LiveModelsPanel, liveTone } from '../live-models';
import { getLiveModels } from '@/lib/api';
import type { LiveProviderModels } from '@/lib/types';

jest.mock('@/lib/api', () => ({
  getLiveModels: jest.fn(),
}));

const answered: LiveProviderModels = {
  provider: 'openai',
  display_name: 'OpenAI',
  reachable: true,
  models: ['gpt-4o', 'gpt-4o-mini'],
  source: 'provider-api',
  error: null,
  checked_at: '2026-12-13T10:00:00Z',
  gone: ['gpt-3.5-turbo'],
  new: ['gpt-4.1'],
};

const refused: LiveProviderModels = {
  provider: 'groq',
  display_name: 'Groq',
  reachable: false,
  models: [],
  source: 'none',
  error: 'the provider could not be asked: 401',
  checked_at: '2026-12-13T10:00:00Z',
  gone: [],
  new: [],
};

describe('the tone of an answer', () => {
  it('keeps a failure a failure', () => {
    expect(liveTone(refused)).toBe('destructive');
  });

  it('warns when the catalogue names a model that is gone', () => {
    expect(liveTone(answered)).toBe('warning');
  });

  it('is quiet when nothing drifted', () => {
    expect(liveTone({ ...answered, gone: [] })).toBe('success');
  });

  it('says nothing when there is no answer at all', () => {
    expect(liveTone(undefined)).toBe('neutral');
  });
});

describe('the live model list', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('has not asked the providers before it is asked', () => {
    render(<LiveModelsPanel />);

    expect(screen.getByText('The providers have not been asked yet.')).toBeInTheDocument();
    expect(getLiveModels).not.toHaveBeenCalled();
  });

  it('shows what the provider serves, what is gone and what is new', async () => {
    (getLiveModels as jest.Mock).mockResolvedValueOnce([answered]);

    render(<LiveModelsPanel />);
    fireEvent.click(screen.getByRole('button', { name: 'Ask the providers' }));

    await waitFor(() => {
      expect(getLiveModels).toHaveBeenCalled();
      expect(screen.getByText('OpenAI')).toBeInTheDocument();
      expect(screen.getByText(/2 models served now/)).toBeInTheDocument();
      expect(screen.getByText('gpt-4o · gpt-4o-mini')).toBeInTheDocument();
      expect(screen.getByText('gpt-3.5-turbo')).toBeInTheDocument();
      expect(screen.getByText('gpt-4.1')).toBeInTheDocument();
    });
  });

  it('carries the reason a provider could not be asked', async () => {
    (getLiveModels as jest.Mock).mockResolvedValueOnce([refused]);

    render(<LiveModelsPanel />);
    fireEvent.click(screen.getByRole('button', { name: 'Ask the providers' }));

    await waitFor(() => {
      expect(screen.getByText('the provider could not be asked: 401')).toBeInTheDocument();
    });
  });

  it('says that there is no provider to ask rather than drawing nothing', async () => {
    (getLiveModels as jest.Mock).mockResolvedValueOnce([]);

    render(<LiveModelsPanel />);
    fireEvent.click(screen.getByRole('button', { name: 'Ask the providers' }));

    await waitFor(() => {
      expect(screen.getByText('This deployment holds no provider that can be asked.')).toBeInTheDocument();
    });
  });

  it('carries a failure of the request itself', async () => {
    (getLiveModels as jest.Mock).mockRejectedValueOnce(new Error('Network down'));

    render(<LiveModelsPanel />);
    fireEvent.click(screen.getByRole('button', { name: 'Ask the providers' }));

    await waitFor(() => {
      expect(screen.getByText('Network down')).toBeInTheDocument();
    });
  });
});

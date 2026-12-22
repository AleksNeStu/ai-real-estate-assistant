import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import ChatPage from '../page';
import { streamChatMessage, ApiError } from '@/lib/api';

// Mock the API module
jest.mock('@/lib/api', () => ({
  streamChatMessage: jest.fn(),
  ApiError: jest.requireActual('@/lib/api/client').ApiError,
}));

const mockCapabilities = jest.fn();
jest.mock('@/hooks/useCapabilities', () => ({
  useCapabilities: () => ({ capabilities: mockCapabilities(), loading: false }),
}));

// The global next-intl mock returns the raw translation key. The page renders
// user-visible English, so the mock resolves the real `en` messages (including
// `{placeholder}` interpolation such as the error apology and the request id).
jest.mock('next-intl', () => {
  const messages = jest.requireActual<Record<string, unknown>>('../../../../../messages/en.json');
  const resolve = (path: string): unknown =>
    path
      .split('.')
      .reduce<unknown>(
        (acc, part) =>
          acc && typeof acc === 'object' ? (acc as Record<string, unknown>)[part] : undefined,
        messages
      );
  const interpolate = (template: string, params?: Record<string, unknown>) =>
    params
      ? template.replace(/\{(\w+)\}/g, (match, name) =>
          name in params ? String(params[name]) : match
        )
      : template;
  return {
    useTranslations: (namespace?: string) => (key: string, params?: Record<string, unknown>) => {
      const value = resolve(namespace ? `${namespace}.${key}` : key);
      return typeof value === 'string' ? interpolate(value, params) : key;
    },
    useLocale: () => 'en',
    useMessages: () => messages,
    NextIntlClientProvider: ({ children }: { children: React.ReactNode }) => children,
  };
});

const mockStream = streamChatMessage as jest.Mock;
beforeEach(() => {
  jest.clearAllMocks();
  mockCapabilities.mockReturnValue(null);
  window.sessionStorage.clear();
});

// Mock scrollIntoView
window.HTMLElement.prototype.scrollIntoView = jest.fn();

describe('ChatPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders chat interface', () => {
    render(<ChatPage />);
    expect(
      screen.getByPlaceholderText('Type your question here to get started...')
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /send message/i })).toBeInTheDocument();
  });

  it('displays initial greeting', () => {
    render(<ChatPage />);
    expect(screen.getByRole('heading', { name: 'AI Assistant' })).toBeInTheDocument();
    expect(
      screen.getByText('Ask questions about properties, neighborhoods, and market trends.')
    ).toBeInTheDocument();
  });

  it('handles message submission', async () => {
    mockStream.mockImplementation(async (_req, onChunk, onStart, onMeta) => {
      onStart?.({ requestId: 'req-1' });
      await new Promise((resolve) => setTimeout(resolve, 0));
      onChunk('This is a real API response');
      await new Promise((resolve) => setTimeout(resolve, 0));
      onMeta?.({});
      return Promise.resolve();
    });

    render(<ChatPage />);

    const input = screen.getByPlaceholderText('Type your question here to get started...');
    const sendButton = screen.getByRole('button', { name: /send message/i });

    await act(async () => {
      fireEvent.change(input, { target: { value: 'Find me a house' } });
      fireEvent.click(sendButton);
    });

    // Wait for user message to appear (state update may be batched)
    await waitFor(() => {
      expect(screen.getByText('Find me a house')).toBeInTheDocument();
    });

    // Input should be cleared
    expect(input).toHaveValue('');

    // Wait for bot response
    await waitFor(() => {
      expect(screen.getByText('This is a real API response')).toBeInTheDocument();
    });
  });

  it('handles loading state', async () => {
    mockStream.mockImplementation(
      () =>
        new Promise<void>((resolve) =>
          setTimeout(() => {
            resolve();
          }, 100)
        )
    );

    render(<ChatPage />);

    const input = screen.getByPlaceholderText('Type your question here to get started...');
    const sendButton = screen.getByRole('button', { name: /send message/i });

    fireEvent.change(input, { target: { value: 'Hello' } });
    fireEvent.click(sendButton);

    expect(screen.getByLabelText('Thinking...')).toBeInTheDocument();
    expect(sendButton).toBeDisabled();

    await waitFor(() => {
      expect(screen.queryByLabelText('Thinking...')).not.toBeInTheDocument();
    });
  });

  it('handles error state', async () => {
    const warnSpy = jest.spyOn(console, 'warn').mockImplementation(() => {});
    mockStream.mockRejectedValueOnce(new ApiError('Failed to start stream', 500, 'req-xyz'));

    render(<ChatPage />);

    const input = screen.getByPlaceholderText('Type your question here to get started...');
    const sendButton = screen.getByRole('button', { name: /send message/i });

    fireEvent.change(input, { target: { value: 'Error' } });
    fireEvent.click(sendButton);

    // The visitor reads a sentence in their language, never the server's text,
    // and the turn that never got a word is gone - one error line remains.
    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
    expect(screen.queryByText(/Failed to start stream/)).not.toBeInTheDocument();
    expect(screen.queryByTestId('chat-assistant-message')).not.toBeInTheDocument();
    expect(screen.getAllByTestId('chat-error')).toHaveLength(1);
    expect(screen.getByText('request_id=req-xyz')).toBeInTheDocument();
    expect(warnSpy).not.toHaveBeenCalled();
    warnSpy.mockRestore();
  });

  it('shows retry button and retries stream', async () => {
    const warnSpy = jest.spyOn(console, 'warn').mockImplementation(() => {});
    mockStream
      .mockRejectedValueOnce(new ApiError('Failed to start stream', 500, 'req-123'))
      .mockImplementationOnce(async (_req, onChunk, _onStart, onMeta) => {
        await new Promise((resolve) => setTimeout(resolve, 0));
        onChunk('Recovered response');
        await new Promise((resolve) => setTimeout(resolve, 0));
        onMeta?.({});
        return Promise.resolve();
      });

    render(<ChatPage />);

    const input = screen.getByPlaceholderText('Type your question here to get started...');
    const sendButton = screen.getByRole('button', { name: /send message/i });

    fireEvent.change(input, { target: { value: 'Retry test' } });
    fireEvent.click(sendButton);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
    });
    expect(screen.getByText('request_id=req-123')).toBeInTheDocument();

    // The retry is quiet: the page's one teal action stays the send button.
    expect(screen.getByRole('button', { name: /retry/i }).className).not.toContain('bg-action');

    fireEvent.click(screen.getByRole('button', { name: /retry/i }));

    await waitFor(() => {
      expect(screen.getByText(/Recovered response/)).toBeInTheDocument();
    });
    expect(screen.queryByTestId('chat-error')).not.toBeInTheDocument();
    expect(warnSpy).not.toHaveBeenCalled();
    warnSpy.mockRestore();
  });

  it('renders sources when provided by stream metadata', async () => {
    mockStream.mockImplementation(async (_req, onChunk, _onStart, onMeta) => {
      await new Promise((resolve) => setTimeout(resolve, 0));
      onChunk('Answer');
      await new Promise((resolve) => setTimeout(resolve, 0));
      onMeta?.({
        sessionId: 'sid-1',
        sources: [{ content: 'Doc', metadata: { id: '1' } }],
        sourcesTruncated: true,
      });
      return Promise.resolve();
    });

    render(<ChatPage />);

    const input = screen.getByPlaceholderText('Type your question here to get started...');
    const sendButton = screen.getByRole('button', { name: /send message/i });

    fireEvent.change(input, { target: { value: 'Show sources' } });
    fireEvent.click(sendButton);

    await waitFor(() => {
      expect(screen.getByText('Answer')).toBeInTheDocument();
    });

    expect(screen.getByText('Citations (1)')).toBeInTheDocument();
    expect(screen.getByText('(truncated)')).toBeInTheDocument();
    // The citation itself is listed; the snippet stays collapsed until expanded.
    expect(screen.getByText('Source 1')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /show snippet/i }));
    expect(screen.getByText('Doc')).toBeInTheDocument();
  });

  it('draws a citation without an invented confidence', async () => {
    mockStream.mockImplementation(async (_req, onChunk, _onStart, onMeta) => {
      onChunk('Answer');
      onMeta?.({
        sources: [
          { content: 'A', metadata: { source: 'register.csv' } },
          { content: 'B', metadata: { source: 'web', confidence: 'high', confidence_score: 0.9 } },
        ],
      });
    });

    render(<ChatPage />);
    fireEvent.change(screen.getByPlaceholderText('Type your question here to get started...'), {
      target: { value: 'Sources please' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send message/i }));

    await waitFor(() => expect(screen.getByText('Citations (2)')).toBeInTheDocument());
    expect(screen.getAllByText('High confidence')).toHaveLength(1);
    expect(screen.queryByText('Medium confidence')).not.toBeInTheDocument();
    expect(screen.queryByText('medium')).not.toBeInTheDocument();
  });

  it('says so when an answer has no sources', async () => {
    mockStream.mockImplementation(async (_req, onChunk) => {
      onChunk('An answer with nothing behind it');
    });

    render(<ChatPage />);
    fireEvent.change(screen.getByPlaceholderText('Type your question here to get started...'), {
      target: { value: 'Anything' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send message/i }));

    await waitFor(() =>
      expect(screen.getByText('No sources for this answer.')).toBeInTheDocument()
    );
  });

  it('lists the tool calls the meta event carries', async () => {
    mockStream.mockImplementation(async (_req, onChunk, _onStart, onMeta) => {
      onChunk('Found two.');
      onMeta?.({
        toolCalls: [
          { name: 'property_search', args: '{"query": "Kraków"}', result: '2 listings found' },
        ],
      });
    });

    render(<ChatPage />);
    fireEvent.change(screen.getByPlaceholderText('Type your question here to get started...'), {
      target: { value: 'Flats in Kraków' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send message/i }));

    await waitFor(() => expect(screen.getByText('Found two.')).toBeInTheDocument());
    expect(screen.getAllByText('property_search').length).toBeGreaterThan(0);
  });

  it('shows the model note once and one thinking indicator', async () => {
    mockStream.mockImplementation(() => new Promise<void>(() => {}));

    render(<ChatPage />);
    expect(screen.getAllByText(/A real AI model answers here/)).toHaveLength(
      1
    );

    fireEvent.change(screen.getByPlaceholderText('Type your question here to get started...'), {
      target: { value: 'Hello' },
    });
    fireEvent.click(screen.getByRole('button', { name: /send message/i }));

    await waitFor(() => expect(screen.getAllByLabelText('Thinking...')).toHaveLength(1));
    expect(document.querySelectorAll('main')).toHaveLength(0);
  });

  it('says why there is no answer, and answers with the key of the visitor', async () => {
    mockCapabilities.mockReturnValue({
      llm: { mode: 'provider', own_key_providers: [{ id: 'openai', label: 'OpenAI' }] },
    });
    mockStream.mockRejectedValueOnce(
      new ApiError('english text of the server', 429, 'req-9', undefined, {
        code: 'model_budget_spent',
        retryAfter: 2 * 3600,
      })
    );
    render(<ChatPage />);

    await act(async () => {
      fireEvent.change(screen.getByTestId('chat-input'), { target: { value: 'Flats in Gdynia' } });
      fireEvent.click(screen.getByTestId('chat-send'));
    });

    const error = await screen.findByTestId('chat-error');
    expect(error).toHaveTextContent("Today's free answers are used up");
    expect(error).toHaveTextContent('New ones open in 2 hours.');
    expect(error).not.toHaveTextContent('english text of the server');

    // The key goes in, and the same question is asked again with it.
    mockStream.mockImplementationOnce(async (_req, onChunk) => onChunk('Three flats.'));
    fireEvent.click(error.querySelector('[data-testid="own-key-open"]') as HTMLElement);
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-of-the-visitor' } });
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Use this key' }));
    });

    expect(await screen.findByText('Three flats.')).toBeInTheDocument();
    expect(mockStream.mock.calls[1][0].message).toBe('Flats in Gdynia');
    expect(screen.queryByTestId('chat-error')).not.toBeInTheDocument();
    expect(screen.getByTestId('own-key-active')).toHaveTextContent('Your OpenAI key answers');
  });

  it('says that there is no model before a question is typed', () => {
    mockCapabilities.mockReturnValue({
      llm: { mode: 'none', own_key_providers: [{ id: 'openai', label: 'OpenAI' }] },
    });
    render(<ChatPage />);

    expect(screen.getByTestId('chat-no-model')).toHaveTextContent(
      'Search and the calculators work without one.'
    );
    expect(screen.queryByText(/A real AI model answers here/)).not.toBeInTheDocument();
  });

  it('keeps the conversation over a page load, and starts anew when asked', async () => {
    mockStream.mockImplementation(async (_req, onChunk, _onStart, onMeta) => {
      onChunk('Two flats in Gdynia.');
      onMeta?.({ sessionId: 'session-1' });
    });
    const first = render(<ChatPage />);
    await act(async () => {
      fireEvent.change(screen.getByTestId('chat-input'), { target: { value: 'Flats in Gdynia' } });
      fireEvent.click(screen.getByTestId('chat-send'));
    });
    await screen.findByText('Two flats in Gdynia.');

    // The page is loaded again: another language, or a look at a listing.
    first.unmount();
    render(<ChatPage />);

    expect(await screen.findByText('Two flats in Gdynia.')).toBeInTheDocument();
    expect(screen.getByText('Flats in Gdynia')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'New conversation' }));
    expect(screen.queryByText('Two flats in Gdynia.')).not.toBeInTheDocument();
    expect(window.sessionStorage.getItem('aire.chat')).toBeNull();
  });

  it('does not submit empty message', async () => {
    render(<ChatPage />);

    const sendButton = screen.getByRole('button', { name: /send message/i });

    fireEvent.click(sendButton);

    expect(mockStream).not.toHaveBeenCalled();
  });
});

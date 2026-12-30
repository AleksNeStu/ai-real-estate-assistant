'use client';

import { useState, useRef, useEffect, useMemo } from 'react';
import { Send, Loader2, Lightbulb, RefreshCw, Info, Plus } from 'lucide-react';
import { streamChatMessage } from '@/lib/api';
import { userErrorMessage } from '@/lib/api/error-message';
import type { ChatResponse, CitationStats } from '@/lib/types';
import CitationDisplay, { type DisplayCitation } from '@/components/CitationDisplay';
import { useLocale, useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { MonoAnnotation } from '@/components/ui/mono-annotation';
import { ToolCard } from '@/components/ui/tool-card';
import { ContextPane } from '@/components/chat/context-pane';
import { ToolResult } from '@/components/chat/tool-result';
import {
  parseStructuredToolCalls,
  parseToolCalls,
  type ToolCall,
} from '@/components/chat/tool-calls';
import { MarkdownMessage } from '@/components/chat/markdown-message';
import { ErrorState } from '@/components/ui/states';
import {
  AUTO_PROVIDER,
  ProviderPicker,
  rememberedProvider,
} from '@/components/chat/provider-picker';
import { OwnKey } from '@/components/model/own-key';
import { noAnswerOf, type NoAnswer } from '@/components/model/no-answer';
import { useCapabilities } from '@/hooks/useCapabilities';
import { forgetChat, readChat, saveChat } from '@/lib/chat-memory';
import { useOwnModelKey } from '@/lib/model-key';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  sources?: ChatResponse['sources'];
  sourcesTruncated?: boolean;
  citationStats?: CitationStats | null;
  intermediateSteps?: ChatResponse['intermediate_steps'];
  /** The calls the agent made to answer this turn. */
  toolCalls?: ToolCall[];
  /** The stream of this answer has ended; what is missing now is missing. */
  done?: boolean;
  isError?: boolean;
  /** The model gave no answer, and this is why. */
  noAnswer?: NoAnswer;
  requestId?: string;
  /** The provider that answered this turn, when the deployment says. */
  answeredBy?: string;
}

/** The meta event of a stream, as `streamChatMessage` hands it over. */
type StreamMeta = Parameters<NonNullable<Parameters<typeof streamChatMessage>[3]>>[0];

/** Change the last message when it is the assistant's answer in progress. */
function updateLastAssistant(
  messages: Message[],
  change: (message: Message) => Message
): Message[] {
  const lastIdx = messages.length - 1;
  if (lastIdx < 0 || messages[lastIdx].role !== 'assistant' || messages[lastIdx].isError) {
    return messages;
  }
  const updated = [...messages];
  updated[lastIdx] = change(updated[lastIdx]);
  return updated;
}

/** The request id an error carries, when it carries one. */
function requestIdOf(error: unknown): string | undefined {
  if (error && typeof error === 'object' && 'request_id' in error) {
    const id = (error as { request_id?: unknown }).request_id;
    if (typeof id === 'string' && id) return id;
  }
  if (error instanceof Error) {
    const match = error.message.match(/request_id=([A-Za-z0-9_-]+)/i);
    if (match && match[1]) return match[1];
  }
  return undefined;
}

/**
 * A source as the citation list draws it.
 *
 * Nothing is invented: a source that carries no confidence is shown without
 * one, never with a made-up "medium" or a 50 % score.
 */
function toCitation(source: NonNullable<ChatResponse['sources']>[number]): DisplayCitation {
  const metadata = (source.metadata || {}) as Record<string, unknown>;
  const confidence = metadata.confidence;
  const score = metadata.confidence_score;
  return {
    source: metadata.source as string | undefined,
    chunk_index: metadata.chunk_index as number | undefined,
    page_number: metadata.page_number as number | undefined,
    paragraph_number: metadata.paragraph_number as number | undefined,
    source_type: (metadata.source_type as DisplayCitation['source_type']) || 'unknown',
    confidence:
      confidence === 'high' || confidence === 'medium' || confidence === 'low'
        ? confidence
        : undefined,
    confidence_score: typeof score === 'number' && Number.isFinite(score) ? score : undefined,
    content_snippet: source.content || null,
    source_url: metadata.source_url as string | undefined,
    source_title:
      (metadata.source_title as string | undefined) ||
      (metadata.title as string | undefined) ||
      (metadata.source as string | undefined),
    citation_hash: metadata.citation_hash as string | undefined,
    is_duplicate: metadata.is_duplicate === true,
    validated: metadata.validated === true,
  };
}

export default function ChatPage() {
  const t = useTranslations('chat');
  const tError = useTranslations('error');
  const tReason = useTranslations('model.reasons');
  const locale = useLocale();

  // Suggested prompts for empty state
  const suggestedPrompts = [
    t('examplePrompts.madrid'),
    t('examplePrompts.krakow'),
    t('examplePrompts.warsaw'),
    t('examplePrompts.mortgage'),
    t('examplePrompts.gardens'),
  ];

  // Which provider answers first: the deployment's offer, the visitor's choice.
  const { capabilities } = useCapabilities();
  const providerChoices = useMemo(() => capabilities?.llm?.choices ?? [], [capabilities]);
  const [provider, setProvider] = useState<string>(AUTO_PROVIDER);
  useEffect(() => {
    if (providerChoices.length) setProvider(rememberedProvider(providerChoices));
  }, [providerChoices]);
  // The providers a visitor may answer with on their own key, and the key.
  const ownKeyProviders = useMemo(
    () => capabilities?.llm?.own_key_providers ?? [],
    [capabilities]
  );
  const ownKey = useOwnModelKey();
  const noModel = capabilities?.llm?.mode === 'none' && !ownKey;
  const providerLabel = (id: string) =>
    [...providerChoices, ...ownKeyProviders].find((choice) => choice.id === id)?.label ?? id;

  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [lastUserMessage, setLastUserMessage] = useState<string | undefined>(undefined);
  const [debugMode, setDebugMode] = useState(false);
  const scrollerRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  // The conversation follows its newest line until the visitor scrolls up
  // to read something older.
  const pinnedRef = useRef(true);
  const hasStarted = messages.length > 0;

  // The conversation of this tab, brought back after a page load. It is read
  // in an effect: the server draws the empty state and has no tab to ask.
  useEffect(() => {
    const saved = readChat<Message>();
    if (!saved) return;
    setMessages(saved.messages);
    setSessionId(saved.sessionId);
    setLastUserMessage(saved.messages.filter((message) => message.role === 'user').at(-1)?.content);
  }, []);
  useEffect(() => {
    // A turn in progress and an error line are not part of the conversation.
    if (isLoading || messages.length === 0) return;
    saveChat({ messages: messages.filter((message) => !message.isError), sessionId });
  }, [messages, isLoading, sessionId]);

  const startAnew = () => {
    forgetChat();
    setMessages([]);
    setSessionId(undefined);
    setLastUserMessage(undefined);
  };

  // Every call the assistant made, in the order it made them. The context
  // pane indexes them; the cards in the conversation are the same calls.
  const toolCalls = useMemo(
    () =>
      messages.flatMap((message, messageIndex) =>
        (message.toolCalls ?? []).map((call, callIndex) => ({
          id: `tool-${messageIndex}-${callIndex}`,
          name: call.name,
        }))
      ),
    [messages]
  );

  const handleSuggestedPrompt = (prompt: string) => {
    setInput(prompt);
    setTimeout(() => {
      formRef.current?.requestSubmit();
    }, 100);
  };

  /**
   * Keep the newest line of the conversation in view - inside the
   * conversation's own scroller and nowhere else.
   *
   * `scrollIntoView` moved the whole page: the route opened 343px down,
   * past its own heading, because the scroller is not the last box of the
   * page (the demo strip is above it, the footer below it).
   */
  useEffect(() => {
    const scroller = scrollerRef.current;
    if (!scroller || !pinnedRef.current) return;
    scroller.scrollTop = scroller.scrollHeight;
  }, [messages]);

  const handleScroll = () => {
    const scroller = scrollerRef.current;
    if (!scroller) return;
    pinnedRef.current =
      scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 32;
  };

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const params = new URLSearchParams(window.location.search);
    setDebugMode(params.get('debug') === '1');
  }, []);

  /**
   * Ask one question and stream its answer into a new assistant turn.
   *
   * A failed stream takes its empty turn away and leaves one error line with
   * a retry in its place - never an empty bubble next to an apology.
   */
  const runStream = async (question: string, sid: string | undefined) => {
    setIsLoading(true);
    setMessages((prev) => [...prev, { role: 'assistant', content: '' }]);

    const applyMeta = ({
      sources,
      sourcesTruncated,
      sessionId: returnedSessionId,
      intermediateSteps,
      toolCalls: structuredCalls,
      provider: answeredBy,
    }: StreamMeta) => {
      if (returnedSessionId && !sessionId) setSessionId(returnedSessionId);
      setMessages((prev) =>
        updateLastAssistant(prev, (message) => {
          // The backend's structured calls win; the parser is the fallback
          // for a path that does not send them yet.
          const structured = parseStructuredToolCalls(structuredCalls);
          const calls = structured.length ? structured : parseToolCalls(intermediateSteps);
          return {
            ...message,
            answeredBy: answeredBy ?? message.answeredBy,
            sources: sources && sources.length ? sources : message.sources,
            sourcesTruncated:
              typeof sourcesTruncated === 'boolean' ? sourcesTruncated : message.sourcesTruncated,
            intermediateSteps:
              intermediateSteps && intermediateSteps.length
                ? intermediateSteps
                : message.intermediateSteps,
            toolCalls: calls.length ? calls : message.toolCalls,
          };
        })
      );
    };

    try {
      await streamChatMessage(
        {
          message: question,
          session_id: sid,
          include_intermediate_steps: true,
          ...(provider !== AUTO_PROVIDER ? { provider } : {}),
        },
        (chunk) => {
          setMessages((prev) =>
            updateLastAssistant(prev, (message) => ({
              ...message,
              content: message.content + chunk,
            }))
          );
        },
        undefined,
        applyMeta
      );
      setMessages((prev) => updateLastAssistant(prev, (message) => ({ ...message, done: true })));
    } catch (error) {
      const noAnswer = noAnswerOf(error, locale) ?? undefined;
      const failure: Message = {
        role: 'assistant',
        content: noAnswer
          ? tReason(`${noAnswer.message}.title`)
          : userErrorMessage(error, tError),
        isError: true,
        noAnswer,
        requestId: requestIdOf(error),
      };
      setMessages((prev) => {
        const lastIdx = prev.length - 1;
        const last = prev[lastIdx];
        // The turn that never got a word is replaced by the error line; a
        // turn that got part of an answer keeps it, and the error follows.
        if (last && last.role === 'assistant' && !last.isError && !last.content) {
          return [...prev.slice(0, lastIdx), failure];
        }
        return [...prev, failure];
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: userMessage }]);
    setLastUserMessage(userMessage);

    const sid =
      sessionId ??
      (typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : undefined);
    if (sid && !sessionId) setSessionId(sid);

    await runStream(userMessage, sid);
  };

  const handleRetry = async () => {
    if (!lastUserMessage || isLoading) return;
    // The error line gives way to the new attempt.
    setMessages((prev) =>
      prev.length > 0 && prev[prev.length - 1].isError ? prev.slice(0, -1) : prev
    );
    await runStream(lastUserMessage, sessionId);
  };

  return (
    <div className="flex h-[calc(100dvh-var(--topbar-h)-var(--strip-h))]">
      {/* The chat shows its title in the welcome panel only, so the route
          would lose its H1 as soon as the first message arrives. One heading
          stays in the document either way: hidden once the conversation
          starts. */}
      <h1 className="sr-only">{t('title')}</h1>
      <div className="flex min-w-0 flex-1 flex-col">
        <div ref={scrollerRef} onScroll={handleScroll} className="flex flex-1 overflow-y-auto">
          <div className="mx-auto flex w-full max-w-read flex-col gap-7 px-6 py-7">
            {/* The honest note about the model behind the answer - where there is one. */}
            {noModel ? null : (
              <div
                className="flex items-center justify-center gap-2.5 rounded-md bg-muted px-3 py-2 text-annot text-muted-foreground"
                role="status"
              >
                <span className="size-1.5 shrink-0 rounded-full bg-success" aria-hidden="true" />
                <span>{t('poweredBy.description')}</span>
              </div>
            )}

            {/* STATE 1: Empty state (zero-data) - before user starts */}
            {!hasStarted && messages.length === 0 && (
              <div
                className="flex flex-col items-start gap-4 py-10"
                role="status"
                aria-live="polite"
              >
                <div className="flex flex-col gap-2">
                  <p className="m-0 text-section font-semibold text-foreground">{t('title')}</p>
                  <p className="m-0 max-w-md text-body text-muted-foreground">{t('description')}</p>
                </div>
                <div className="flex flex-col gap-2">
                  <span className="flex items-center gap-2 text-annot text-muted-foreground">
                    <Lightbulb className="size-4" aria-hidden="true" />
                    {t('emptyState.suggestions')}
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {suggestedPrompts.map((prompt, idx) => (
                      <button
                        key={idx}
                        type="button"
                        data-testid="chat-suggestion"
                        onClick={() => handleSuggestedPrompt(prompt)}
                        className="rounded-full border border-border px-3 py-1.5 text-app text-foreground transition-colors hover:bg-muted disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-ring"
                        disabled={isLoading}
                      >
                        {prompt}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* STATE 3 & 4: Message list (Populated state + inline errors) */}
            {messages.map((message, index) =>
              message.role === 'user' ? (
                <div key={index} className="flex justify-end">
                  <p
                    data-testid="chat-user-message"
                    className="m-0 max-w-xl rounded-lg bg-muted px-3.5 py-2.5 text-app text-foreground"
                  >
                    {message.content}
                  </p>
                </div>
              ) : message.isError ? (
                /* A failed answer is one error line with a quiet retry: the
                   sentence is the visitor's language, never the server's. */
                <div key={index} data-testid="chat-error">
                  <ErrorState
                    className="py-4"
                    title={message.content}
                    description={
                      message.noAnswer
                        ? tReason(`${message.noAnswer.message}.body`, {
                            when: message.noAnswer.when,
                          })
                        : undefined
                    }
                    action={
                      <div className="flex flex-wrap items-center gap-3">
                        {message.noAnswer?.ownKey && !ownKey ? (
                          <OwnKey
                            providers={ownKeyProviders}
                            onSaved={handleRetry}
                            variant="outline"
                          />
                        ) : null}
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={handleRetry}
                          disabled={isLoading}
                          className="gap-2"
                        >
                          <RefreshCw className="size-3" aria-hidden="true" />
                          {t('retry.button')}
                        </Button>
                        {message.requestId ? (
                          <MonoAnnotation>
                            {t('retry.requestId', { id: message.requestId })}
                          </MonoAnnotation>
                        ) : null}
                      </div>
                    }
                  />
                </div>
              ) : (
                <div
                  key={index}
                  data-testid="chat-assistant-message"
                  className="grid grid-cols-[28px_minmax(0,1fr)] gap-3.5"
                  aria-live="polite"
                >
                  <AssistantMark />
                  <div className="flex min-w-0 flex-col gap-3">
                    <div className="min-w-0 break-words">
                      {!message.content && !message.done ? (
                        /* The one thinking indicator: the turn itself. */
                        <span
                          className="flex items-center gap-2 text-app text-muted-foreground"
                          role="status"
                          aria-label={t('loading.thinking')}
                        >
                          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                          {t('loading.thinking')}
                        </span>
                      ) : (
                        <MarkdownMessage>{message.content}</MarkdownMessage>
                      )}
                    </div>

                    {/* The calls the agent made, one card each. */}
                    {message.toolCalls && message.toolCalls.length > 0 ? (
                      <div className="flex flex-col gap-3">
                        {message.toolCalls.map((call, callIndex) => (
                          <div
                            key={`tool-${index}-${callIndex}`}
                            id={`tool-${index}-${callIndex}`}
                            className="scroll-mt-4"
                          >
                            <ToolCard
                              name={call.name}
                              args={call.args}
                              result={<ToolResult observation={call.result} />}
                              resultLabel={t('toolCard.result')}
                              stepsLabel={t('toolCard.steps')}
                              sourcesLabel={t('toolCard.sources')}
                            />
                          </div>
                        ))}
                      </div>
                    ) : null}

                    {/* The sources belong to the answer, not to a card. An
                        answer that arrived without any says so. */}
                    {message.sources && message.sources.length > 0 ? (
                      <CitationDisplay
                        citations={message.sources.map(toCitation)}
                        stats={message.citationStats}
                        truncated={message.sourcesTruncated}
                      />
                    ) : message.done && message.content ? (
                      <p
                        className="m-0 text-annot text-muted-foreground"
                        data-testid="chat-no-sources"
                      >
                        {t('sources.none')}
                      </p>
                    ) : null}

                    {/* Intermediate steps (debug mode) */}
                    {debugMode &&
                      message.intermediateSteps &&
                      message.intermediateSteps.length > 0 && (
                        <details className="rounded-md border bg-muted/30 px-3 py-2 text-annot">
                          <summary className="cursor-pointer select-none font-medium">
                            {t('debug.trace', { count: message.intermediateSteps.length })}
                          </summary>
                          <pre className="mt-2 whitespace-pre-wrap break-words font-mono text-annot leading-snug">
                            {JSON.stringify(message.intermediateSteps, null, 2)}
                          </pre>
                        </details>
                      )}

                    {/* The disclosure the law asks for, at the end of the answer. */}
                    {message.content ? (
                      <div className="flex items-start gap-2 text-annot text-muted-foreground">
                        <Info className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
                        <p className="m-0">
                          {t('aiDisclaimer')}
                          {message.answeredBy ? (
                            <>
                              {' '}
                              <MonoAnnotation data-testid="chat-answered-by">
                                {t('provider.answeredBy', {
                                  provider: providerLabel(message.answeredBy),
                                })}
                              </MonoAnnotation>
                            </>
                          ) : null}
                        </p>
                      </div>
                    ) : null}
                  </div>
                </div>
              )
            )}
          </div>
        </div>

        {/* The composer */}
        <div className="mx-auto flex w-full max-w-read flex-col gap-2.5 px-6 pb-6 pt-4">
          {noModel ? (
            <p
              className="m-0 border-t border-border pt-3 text-app text-muted-foreground"
              role="status"
              data-testid="chat-no-model"
            >
              <span className="font-semibold text-foreground">
                {tReason('notConfigured.title')}
              </span>{' '}
              {tReason('notConfigured.body')}
            </p>
          ) : null}
          <form method="post" ref={formRef} onSubmit={handleSubmit}>
          <div className="flex gap-2">
            <input
              data-testid="chat-input"
              className="h-12 flex-1 rounded-lg border border-input bg-background px-3.5 text-app file:border-0 file:bg-transparent file:text-app file:font-medium placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:outline-ring disabled:cursor-not-allowed disabled:opacity-50"
              placeholder={hasStarted ? t('input.placeholderStarted') : t('input.placeholderEmpty')}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isLoading}
              aria-label={t('input.ariaLabel')}
            />
            <Button
              type="submit"
              size="icon"
              data-testid="chat-send"
              aria-label={isLoading ? t('input.ariaLabelSending') : t('input.ariaLabelSend')}
              disabled={isLoading || !input.trim()}
              className="size-12 shrink-0 rounded-lg"
            >
              {isLoading ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Send className="size-4" />
              )}
            </Button>
          </div>
          </form>
          <div className="flex flex-wrap items-center justify-between gap-2">
            {/* A choice among the deployment's providers means nothing while the
                visitor's own account answers. */}
            {ownKey ? null : (
              <ProviderPicker
                choices={providerChoices}
                value={provider}
                onChange={setProvider}
                disabled={isLoading}
              />
            )}
            <OwnKey providers={ownKeyProviders} />
            {hasStarted ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="gap-2"
                onClick={startAnew}
                disabled={isLoading}
              >
                <Plus className="size-3.5" aria-hidden="true" />
                {t('newConversation')}
              </Button>
            ) : null}
          </div>
        </div>
      </div>

      {/* The pane is the index of the calls the assistant made. With no
          call to index it is a column of empty air beside the conversation,
          and the 760px column reads as pushed to the left. It appears with
          the first call. */}
      {toolCalls.length > 0 ? (
        <ContextPane
          className="hidden lg:flex"
          tools={toolCalls}
          sessionId={sessionId}
          requestId={messages.find((message) => message.requestId)?.requestId}
        />
      ) : null}
    </div>
  );
}

/** The assistant's mark: the square the prototype puts beside every turn. */
function AssistantMark() {
  return (
    <span
      className="flex size-7 shrink-0 select-none items-center justify-center rounded-md bg-foreground text-background"
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 16 16"
        width="14"
        height="14"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
      >
        <path d="M3 10.5 8 5l5 5.5" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="8" cy="12.5" r="1.4" fill="currentColor" stroke="none" />
      </svg>
    </span>
  );
}

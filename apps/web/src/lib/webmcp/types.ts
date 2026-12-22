/**
 * WebMCP, as Chrome documents it (imperative API, updated 2026-11-26).
 *
 * A page declares tools and an agent in the visitor's browser calls them
 * instead of reading pixels. It is a proposal behind an origin trial, so
 * everything here is optional: a browser without `document.modelContext`
 * never notices.
 */
export interface ToolAnnotations {
  /** The tool only reads: nothing on the page or the server changes. */
  readOnlyHint?: boolean;
  /** The answer carries text this site did not write (a listing's title). */
  untrustedContentHint?: boolean;
  /** The action matters or cannot be undone; the agent asks the person first. */
  consequentialHint?: boolean;
}

export interface WebMcpTool {
  name: string;
  description: string;
  inputSchema: {
    type: 'object';
    properties: Record<string, Record<string, unknown>>;
    required?: string[];
    additionalProperties: false;
  };
  annotations: ToolAnnotations;
  execute: (input: Record<string, unknown>, context?: { signal?: AbortSignal }) => Promise<string>;
}

export interface ModelContext {
  registerTool: (tool: WebMcpTool, options?: { signal?: AbortSignal }) => Promise<void> | void;
}

declare global {
  interface Document {
    modelContext?: ModelContext;
  }
}

declare module 'react' {
  // The declarative half: a plain form an agent may fill in. The person still
  // presses the button - `toolautosubmit` is never set on this site.
  interface FormHTMLAttributes<T> {
    toolname?: string;
    tooldescription?: string;
  }
  interface InputHTMLAttributes<T> {
    toolparamdescription?: string;
  }
}

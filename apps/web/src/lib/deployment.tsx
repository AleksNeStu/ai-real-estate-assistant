'use client';

import { createContext, useContext, type ReactNode } from 'react';

/**
 * What the server knows about this deployment and the browser has to know too.
 *
 * `NEXT_PUBLIC_DEMO_MODE` is set where the published image runs, and a
 * `NEXT_PUBLIC_*` value reaches the browser only when it was there at build
 * time. A client component that read it drew one page on the server and another
 * in the browser: the demo strip stayed on the screen as a node nobody owned.
 * The layout reads the value on the server and hands it down here.
 */
const DemoContext = createContext(false);

export function DeploymentProvider({ demo, children }: { demo: boolean; children: ReactNode }) {
  return <DemoContext.Provider value={demo}>{children}</DemoContext.Provider>;
}

/** True on a deployment that runs in demo mode. */
export function useIsDemo(): boolean {
  return useContext(DemoContext);
}

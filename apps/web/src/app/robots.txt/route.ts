import { robotsTxt } from '@/lib/robots-txt';

export const dynamic = 'force-static';

export function GET(): Response {
  return new Response(robotsTxt(), { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}

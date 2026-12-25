import { webManifest } from '@/lib/web-manifest';

export const dynamic = 'force-static';

export function GET(): Response {
  return Response.json(webManifest());
}

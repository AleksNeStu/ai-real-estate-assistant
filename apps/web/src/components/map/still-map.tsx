import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

/**
 * A still of the product's own map with live marks on it.
 *
 * A picture of the product (the landing) shows the map without loading the map
 * engine: the ground is a capture of our two styles, one per theme, and the
 * marks are the same HTML the live map draws, placed by the projection the
 * capture was taken with. So a price on the picture is text - it is read,
 * translated and tested like any other - and only the streets are pixels.
 */
const WIDTH = 1200;
const HEIGHT = 900;

/** The view each still was captured at. The files and these numbers are one thing. */
export const STILLS = {
  krakow: { center: [19.9222, 50.0702], zoom: 13.6 },
  poland: { center: [19.5, 52.1], zoom: 6.05 },
} as const;

export type StillName = keyof typeof STILLS;

function project(lon: number, lat: number, zoom: number): [number, number] {
  const world = 512 * 2 ** zoom;
  const sin = Math.sin((lat * Math.PI) / 180);
  return [
    ((lon + 180) / 360) * world,
    (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * world,
  ];
}

/** Where a coordinate falls on a still, in percent of its box. */
export function stillPosition(
  name: StillName,
  lon: number,
  lat: number
): { left: number; top: number } {
  const { center, zoom } = STILLS[name];
  const [x, y] = project(lon, lat, zoom);
  const [cx, cy] = project(center[0], center[1], zoom);
  return {
    left: ((x - cx + WIDTH / 2) / WIDTH) * 100,
    top: ((y - cy + HEIGHT / 2) / HEIGHT) * 100,
  };
}

export interface StillMark {
  key: string;
  lon: number;
  lat: number;
  content: ReactNode;
}

export function StillMap({
  name,
  marks,
  label,
  className,
  credit = true,
}: {
  name: StillName;
  marks: StillMark[];
  /** What the picture shows, for a reader who does not see it. */
  label: string;
  className?: string;
  /** Off only where the same still stands beside this one with its credit. */
  credit?: boolean;
}) {
  return (
    <figure
      className={cn('relative m-0 overflow-hidden bg-muted', className)}
      data-testid={`still-${name}`}
    >
      {/* The still covers the frame and keeps its proportion, so the marks,
          placed in percent of the still, stay on their streets. */}
      <div
        role="img"
        aria-label={label}
        className="absolute left-1/2 top-1/2 aspect-4/3 min-h-full min-w-full -translate-x-1/2 -translate-y-1/2"
      >
        <img
          src={`/map/still-${name}-dark.webp`}
          alt=""
          width={WIDTH}
          height={HEIGHT}
          loading="lazy"
          decoding="async"
          className="absolute inset-0 hidden size-full object-cover dark:block"
        />
        <img
          src={`/map/still-${name}-light.webp`}
          alt=""
          width={WIDTH}
          height={HEIGHT}
          loading="lazy"
          decoding="async"
          className="absolute inset-0 size-full object-cover dark:hidden"
        />
        {marks.map((mark) => {
          const { left, top } = stillPosition(name, mark.lon, mark.lat);
          return (
            <span
              key={mark.key}
              className="absolute -translate-x-1/2 -translate-y-1/2"
              style={{ left: `${left}%`, top: `${top}%` }}
            >
              {mark.content}
            </span>
          );
        })}
      </div>
      {credit ? (
        <figcaption className="absolute bottom-0 right-0 rounded-tl-md bg-popover px-2 py-0.5 text-micro text-muted-foreground">
          © OpenMapTiles © OpenStreetMap
        </figcaption>
      ) : null}
    </figure>
  );
}

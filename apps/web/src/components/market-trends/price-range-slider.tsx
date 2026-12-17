'use client';

import { useRef } from 'react';

import { cn } from '@/lib/utils';

/** A round step for a price scale: 1, 2 or 5 times a power of ten. */
export function priceStep(min: number, max: number): number {
  const span = Math.max(1, max - min);
  const raw = span / 200;
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const normalised = raw / magnitude;
  const nice = normalised <= 1 ? 1 : normalised <= 2 ? 2 : normalised <= 5 ? 5 : 10;
  return Math.max(1, nice * magnitude);
}

export interface PriceRangeSliderProps {
  min: number;
  max: number;
  value: [number, number];
  onChange: (value: [number, number]) => void;
  /** Formats a price for aria-valuetext. */
  formatValue: (value: number) => string;
  /** Accessible names of the two thumbs. */
  minLabel: string;
  maxLabel: string;
  /** A marker on the track - the median of the filtered sales. */
  marker?: number | null;
  className?: string;
  testId?: string;
}

/**
 * A two-thumb price range slider.
 *
 * Pointer dragging (mouse, touch, pen), a click on the track that moves the
 * nearer thumb, and the keyboard (arrows, PageUp/PageDown, Home/End) all
 * drive the same range. Each thumb is a `role="slider"` with its bounds and
 * current value exposed; the thumbs never cross.
 */
export function PriceRangeSlider({
  min,
  max,
  value,
  onChange,
  formatValue,
  minLabel,
  maxLabel,
  marker = null,
  className,
  testId = 'price-range-slider',
}: PriceRangeSliderProps) {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<0 | 1 | null>(null);
  const span = max - min;
  const step = priceStep(min, max);
  const bigStep = Math.max(step * 10, Math.round(span / 20));

  const percent = (price: number): number => {
    if (span <= 0) return 0;
    return Math.min(100, Math.max(0, ((price - min) / span) * 100));
  };

  const emit = (index: 0 | 1, raw: number) => {
    const clamped = Math.max(min, Math.min(max, raw));
    if (index === 0) onChange([Math.min(clamped, value[1]), value[1]]);
    else onChange([value[0], Math.max(clamped, value[0])]);
  };

  const valueFromClientX = (clientX: number, rect: DOMRect): number => {
    const ratio = rect.width > 0 ? Math.min(1, Math.max(0, (clientX - rect.left) / rect.width)) : 0;
    const raw = min + ratio * span;
    return Math.round((raw - min) / step) * step + min;
  };

  const handlePointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0 || span <= 0) return;
    const raw = valueFromClientX(event.clientX, rect);
    const index: 0 | 1 = Math.abs(raw - value[0]) <= Math.abs(raw - value[1]) ? 0 : 1;
    dragRef.current = index;
    try {
      event.currentTarget.setPointerCapture?.(event.pointerId);
    } catch {
      // jsdom and older browsers have no pointer capture; drag still works
      // over the track through the move handler.
    }
    emit(index, raw);
  };

  const handlePointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (dragRef.current === null) return;
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0) return;
    emit(dragRef.current, valueFromClientX(event.clientX, rect));
  };

  const handlePointerEnd = (event: React.PointerEvent<HTMLDivElement>) => {
    dragRef.current = null;
    try {
      event.currentTarget.releasePointerCapture?.(event.pointerId);
    } catch {
      // Nothing was captured.
    }
  };

  const handleKeyDown = (index: 0 | 1) => (event: React.KeyboardEvent<HTMLButtonElement>) => {
    let next = value[index];
    const large = event.shiftKey ? bigStep : step;
    switch (event.key) {
      case 'ArrowRight':
      case 'ArrowUp':
        next += large;
        break;
      case 'ArrowLeft':
      case 'ArrowDown':
        next -= large;
        break;
      case 'PageUp':
        next += bigStep;
        break;
      case 'PageDown':
        next -= bigStep;
        break;
      case 'Home':
        next = index === 0 ? min : value[0];
        break;
      case 'End':
        next = index === 0 ? value[1] : max;
        break;
      default:
        return;
    }
    event.preventDefault();
    event.stopPropagation();
    emit(index, next);
  };

  const lowPercent = percent(value[0]);
  const highPercent = percent(value[1]);
  const markerPercent = marker !== null ? percent(marker) : null;

  return (
    <div className={cn('relative h-7 select-none', className)} data-testid={testId}>
      <div
        ref={trackRef}
        className="absolute inset-x-0 top-1/2 h-7 -translate-y-1/2 cursor-pointer"
        style={{ touchAction: 'none' }}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerEnd}
        onPointerCancel={handlePointerEnd}
        data-testid={`${testId}-track`}
      >
        <div className="absolute left-0 right-0 top-1/2 h-0.5 -translate-y-1/2 bg-border" />
        <div
          className="absolute top-1/2 h-2 -translate-y-1/2 rounded-sm bg-foreground"
          style={{ left: `${lowPercent}%`, width: `${Math.max(0, highPercent - lowPercent)}%` }}
          data-testid={`${testId}-fill`}
        />
        {markerPercent !== null ? (
          <div
            className="pointer-events-none absolute top-1/2 h-5 w-0.5 -translate-y-1/2 bg-action"
            style={{ left: `${markerPercent}%` }}
            aria-hidden="true"
          />
        ) : null}
        <button
          type="button"
          role="slider"
          aria-label={minLabel}
          aria-orientation="horizontal"
          aria-valuemin={min}
          aria-valuemax={value[1]}
          aria-valuenow={value[0]}
          aria-valuetext={formatValue(value[0])}
          className="absolute top-1/2 h-5 w-2.5 -translate-x-1/2 -translate-y-1/2 cursor-ew-resize rounded-full border border-border bg-background shadow focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          style={{ left: `${lowPercent}%` }}
          onKeyDown={handleKeyDown(0)}
          data-testid={`${testId}-min`}
        />
        <button
          type="button"
          role="slider"
          aria-label={maxLabel}
          aria-orientation="horizontal"
          aria-valuemin={value[0]}
          aria-valuemax={max}
          aria-valuenow={value[1]}
          aria-valuetext={formatValue(value[1])}
          className="absolute top-1/2 h-5 w-2.5 -translate-x-1/2 -translate-y-1/2 cursor-ew-resize rounded-full border border-border bg-background shadow focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          style={{ left: `${highPercent}%` }}
          onKeyDown={handleKeyDown(1)}
          data-testid={`${testId}-max`}
        />
      </div>
    </div>
  );
}

export default PriceRangeSlider;

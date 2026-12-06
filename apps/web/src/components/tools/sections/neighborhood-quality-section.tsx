'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { neighborhoodQualityApi } from '@/lib/api';
import type { NeighborhoodQualityResult } from '@/lib/types';
import { ScoreBar } from '../score-bar';
import { ToolOutput } from '../tool-output';
import { ToolField, ToolForm, parseNumber } from '../tool-form';
import { useToolCall } from '../use-tool-call';

export function NeighborhoodQualitySection() {
  const t = useTranslations('pages.tools');
  const [propertyId, setPropertyId] = useState('');
  const [lat, setLat] = useState('');
  const [lon, setLon] = useState('');
  const [city, setCity] = useState('');
  const [neighborhood, setNeighborhood] = useState('');
  const call = useToolCall<NeighborhoodQualityResult>();

  // A factor nobody could measure carries no score: a dash, never a zero.
  const scoreColor = (score: number | null): string => {
    if (score === null) return 'text-muted-foreground';
    if (score >= 85) return 'text-success';
    if (score >= 70) return 'text-chart-7-ink';
    if (score >= 40) return 'text-warning';
    return 'text-destructive';
  };

  const ratingLabel = (score: number | null): string => {
    if (score === null) return '—';
    if (score >= 85) return t('neighborhood.excellent');
    if (score >= 70) return t('neighborhood.good');
    if (score >= 55) return t('neighborhood.fair');
    if (score >= 40) return t('neighborhood.poor');
    return t('neighborhood.veryPoor');
  };

  const submit = () => {
    if (!propertyId.trim()) {
      call.invalid(t('validation.required', { field: t('propertyId') }));
      return;
    }
    for (const [value, label] of [
      [lat, t('neighborhood.latitude')],
      [lon, t('neighborhood.longitude')],
    ] as const) {
      if (value.trim() && parseNumber(value) === null) {
        call.invalid(t('validation.number', { field: label }));
        return;
      }
    }
    void call.run(() =>
      neighborhoodQualityApi({
        property_id: propertyId.trim(),
        latitude: parseNumber(lat) ?? undefined,
        longitude: parseNumber(lon) ?? undefined,
        city: city.trim() || undefined,
        neighborhood: neighborhood.trim() || undefined,
      })
    );
  };

  const data = call.data;
  const sources = Array.isArray(data?.data_sources) ? data.data_sources : [];

  return (
    <ToolForm
      title={t('neighborhood.title')}
      onSubmit={submit}
      error={call.error}
      hint={call.hint}
      actions={
        <Button type="submit" disabled={call.loading}>
          {call.loading ? t('neighborhood.analyzing') : t('analyze')}
        </Button>
      }
      output={
        data ? (
          <ToolOutput name="neighborhood_quality" raw={data}>
            <div className="space-y-4">
              <div className="flex items-center gap-4">
                <h3 className="m-0 text-lede font-semibold">
                  {t('neighborhood.overallScore')}:{' '}
                  <span className={`${scoreColor(data.overall_score)} font-mono text-title`}>
                    {data.overall_score === null ? '—' : data.overall_score.toFixed(1)}
                  </span>
                  <span className="font-mono">/100</span>
                </h3>
                <span
                  className={`rounded-sm bg-muted px-2 py-1 text-app ${scoreColor(data.overall_score)}`}
                >
                  {ratingLabel(data.overall_score)}
                </span>
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <ScoreBar label={t('neighborhood.safety')} score={data.safety_score} weight="25%" />
                <ScoreBar
                  label={t('neighborhood.schools')}
                  score={data.schools_score}
                  weight="20%"
                />
                <ScoreBar
                  label={t('neighborhood.amenities')}
                  score={data.amenities_score}
                  weight="20%"
                />
                <ScoreBar
                  label={t('neighborhood.walkability')}
                  score={data.walkability_score}
                  weight="20%"
                />
                <ScoreBar
                  label={t('neighborhood.greenSpace')}
                  score={data.green_space_score}
                  weight="15%"
                />
              </div>
              <div className="text-app">
                <p className="m-0 font-semibold">{t('neighborhood.location')}</p>
                <p className="m-0">{t('fields.city', { value: data.city || '—' })}</p>
                <p className="m-0">
                  {t('fields.neighborhood', { value: data.neighborhood || '—' })}
                </p>
                <p className="m-0 font-mono">
                  {t('neighborhood.coordinates', {
                    lat: data.latitude?.toFixed(4) || '—',
                    lon: data.longitude?.toFixed(4) || '—',
                  })}
                </p>
                <p className="m-0 mt-2 text-muted-foreground">
                  {t('neighborhood.dataSources', {
                    sources: sources.length ? sources.join(', ') : '—',
                  })}
                </p>
              </div>
            </div>
          </ToolOutput>
        ) : null
      }
    >
      <div className="grid grid-cols-2 gap-3">
        <ToolField
          id="nq-pid"
          label={t('propertyId')}
          placeholder={t('propertyId')}
          value={propertyId}
          onChange={(e) => setPropertyId(e.target.value)}
        />
        <ToolField
          id="nq-lat"
          label={t('neighborhood.latitude')}
          placeholder={t('neighborhood.latitude')}
          inputMode="decimal"
          value={lat}
          onChange={(e) => setLat(e.target.value)}
        />
        <ToolField
          id="nq-lon"
          label={t('neighborhood.longitude')}
          placeholder={t('neighborhood.longitude')}
          inputMode="decimal"
          value={lon}
          onChange={(e) => setLon(e.target.value)}
        />
        <ToolField
          id="nq-city"
          label={t('neighborhood.city')}
          placeholder={t('neighborhood.city')}
          value={city}
          onChange={(e) => setCity(e.target.value)}
        />
        <ToolField
          id="nq-neighborhood"
          className="col-span-2"
          label={t('neighborhood.neighborhood')}
          placeholder={t('neighborhood.neighborhood')}
          value={neighborhood}
          onChange={(e) => setNeighborhood(e.target.value)}
        />
      </div>
    </ToolForm>
  );
}

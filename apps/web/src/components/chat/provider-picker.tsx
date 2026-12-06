'use client';

import { useEffect } from 'react';
import { useTranslations } from 'next-intl';

import type { ProviderChoice } from '@/lib/api/capabilities';

/** The value meaning "the deployment's own order". */
export const AUTO_PROVIDER = 'auto';

const STORAGE_KEY = 'aire.chat.provider';
const REGION_ORDER: ProviderChoice['region'][] = ['aggregator', 'eu', 'us', 'cn', 'local', 'other'];

/** The visitor's last choice, if the deployment still offers it. */
export function rememberedProvider(choices: ProviderChoice[]): string {
  if (typeof window === 'undefined') return AUTO_PROVIDER;
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored && choices.some((choice) => choice.id === stored) ? stored : AUTO_PROVIDER;
  } catch {
    return AUTO_PROVIDER;
  }
}

interface ProviderPickerProps {
  choices: ProviderChoice[];
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

/**
 * Which provider answers first: an aggregator or a provider of a region.
 *
 * The list is the deployment's own offer (`capabilities.llm.choices`); the
 * rest of its cascade still follows the choice, so a provider that fails
 * never costs the visitor an answer. With one provider or none there is
 * nothing to choose and the control is not drawn.
 */
export function ProviderPicker({ choices, value, onChange, disabled }: ProviderPickerProps) {
  const t = useTranslations('chat.provider');

  useEffect(() => {
    try {
      if (value === AUTO_PROVIDER) window.localStorage.removeItem(STORAGE_KEY);
      else window.localStorage.setItem(STORAGE_KEY, value);
    } catch {
      // A browser without storage forgets the choice; it still works.
    }
  }, [value]);

  if (choices.length < 2) return null;

  const groups = REGION_ORDER.map((region) => ({
    region,
    items: choices.filter((choice) => choice.region === region),
  })).filter((group) => group.items.length > 0);

  return (
    <label className="flex items-center gap-2 text-annot text-muted-foreground">
      <span>{t('label')}</span>
      <select
        data-testid="chat-provider"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        className="h-8 rounded-md border border-input bg-background px-2 text-annot text-foreground focus-visible:outline-none focus-visible:outline-2 focus-visible:outline-ring/50 disabled:opacity-50"
      >
        <option value={AUTO_PROVIDER}>{t('auto')}</option>
        {groups.map((group) => (
          <optgroup key={group.region} label={t(`regions.${group.region}`)}>
            {group.items.map((choice) => (
              <option key={choice.id} value={choice.id}>
                {choice.label}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}

'use client';

import { useTranslations } from 'next-intl';

import { buttonVariants } from '@/components/ui/button';
import { Modal } from '@/components/ui/modal';
import { exportAddress } from '@/lib/api';
import type { ListingsFormat } from '@/lib/types';

const FORMATS: ListingsFormat[] = ['xlsx', 'csv', 'zip'];

/** The listings leave in a file. The browser fetches it: an archive can be large. */
export function ExportDialog({ onClose }: { onClose: () => void }) {
  const t = useTranslations('workspace.export');
  const tCommon = useTranslations('common');

  return (
    <Modal
      open
      onClose={onClose}
      title={t('title')}
      description={t('description')}
      closeLabel={tCommon('close')}
    >
      <div className="flex flex-col items-start gap-3">
        {FORMATS.map((format) => (
          <a
            key={format}
            href={exportAddress(format)}
            download
            className={buttonVariants({ variant: 'outline' })}
          >
            {t(format)}
          </a>
        ))}
        <p className="m-0 text-label text-muted-foreground">{t('zipHint')}</p>
      </div>
    </Modal>
  );
}

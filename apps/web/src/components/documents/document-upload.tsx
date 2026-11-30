'use client';

import { useCallback, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Upload, X, FileText, Loader2, CheckCircle } from 'lucide-react';
import { uploadDocument } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { ErrorState } from '@/components/ui/states';
import type { DocumentUploadResponse, DocumentCategory } from '@/lib/types';

interface DocumentUploadProps {
  propertyId?: string;
  onUploadSuccess?: (document: DocumentUploadResponse) => void;
  onCancel?: () => void;
}

const ACCEPTED_TYPES = '.pdf,.doc,.docx,.jpg,.jpeg,.png';
const MAX_SIZE_MB = 10;

const CATEGORIES: { value: DocumentCategory | ''; labelKey: string }[] = [
  { value: '', labelKey: 'selectCategory' },
  { value: 'contract', labelKey: 'contract' },
  { value: 'inspection', labelKey: 'inspection' },
  { value: 'photo', labelKey: 'photo' },
  { value: 'financial', labelKey: 'financial' },
  { value: 'other', labelKey: 'other' },
];

export function DocumentUpload({ propertyId, onUploadSuccess, onCancel }: DocumentUploadProps) {
  const t = useTranslations('documents');
  const [file, setFile] = useState<File | null>(null);
  const [category, setCategory] = useState<string>('');
  const [description, setDescription] = useState('');
  const [tags, setTags] = useState('');
  const [expiryDate, setExpiryDate] = useState('');
  const [uploading, setUploading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const validateFile = useCallback(
    (file: File): string | null => {
      const ext = '.' + file.name.split('.').pop()?.toLowerCase();
      const validExts = ACCEPTED_TYPES.split(',');
      if (!validExts.includes(ext)) {
        return t('upload.invalidType', { ext, types: ACCEPTED_TYPES });
      }
      if (file.size > MAX_SIZE_MB * 1024 * 1024) {
        return t('errors.tooLarge');
      }
      return null;
    },
    [t]
  );

  const handleFileSelect = useCallback(
    (selectedFile: File) => {
      const validationError = validateFile(selectedFile);
      if (validationError) {
        setError(validationError);
        return;
      }
      setFile(selectedFile);
      setError(null);
    },
    [validateFile]
  );

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const droppedFile = e.dataTransfer.files[0];
      if (droppedFile) {
        handleFileSelect(droppedFile);
      }
    },
    [handleFileSelect]
  );

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback(() => {
    setIsDragging(false);
  }, []);

  const handleUpload = async () => {
    if (!file) return;

    setUploading(true);
    setError(null);

    try {
      const response = await uploadDocument(file, {
        property_id: propertyId,
        category: category || undefined,
        tags: tags
          ? tags
              .split(',')
              .map((t) => t.trim())
              .filter(Boolean)
          : undefined,
        description: description || undefined,
        expiry_date: expiryDate || undefined,
      });

      setSuccess(true);
      setTimeout(() => {
        onUploadSuccess?.(response);
      }, 1500);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('errors.uploadFailed'));
    } finally {
      setUploading(false);
    }
  };

  if (success) {
    return (
      <div className="flex flex-col items-center justify-center py-8 text-center">
        <CheckCircle className="h-12 w-12 text-success mb-4" />
        <h3 className="text-lede font-semibold">{t('upload.success')}</h3>
        <p className="text-app text-muted-foreground mt-1">{file?.name}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* The drop zone. The file input is the control: it stays in the page -
          visually hidden, not removed - so a keyboard reaches it with Tab and
          opens it with Space, and the zone is its label, so a click anywhere
          in it opens the picker. */}
      <div onDrop={handleDrop} onDragOver={handleDragOver} onDragLeave={handleDragLeave}>
        <input
          id="file-input"
          type="file"
          accept={ACCEPTED_TYPES}
          className="sr-only"
          onChange={(e) => e.target.files?.[0] && handleFileSelect(e.target.files[0])}
        />

        {file ? (
          <div
            className={`flex items-center justify-center gap-3 rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
              isDragging ? 'border-action bg-action/5' : 'border-success bg-success/10'
            }`}
          >
            <FileText className="h-8 w-8 text-success" />
            <div className="text-left">
              <p className="font-medium">{file.name}</p>
              <p className="text-app text-muted-foreground">
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </p>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={(e) => {
                e.stopPropagation();
                setFile(null);
              }}
              className="ml-2 h-7 w-7 hover:bg-muted"
              aria-label={t('upload.removeFile')}
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        ) : (
          <label
            htmlFor="file-input"
            className={`block cursor-pointer rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
              isDragging
                ? 'border-action bg-action/5'
                : 'border-muted-foreground/25 hover:border-action/50'
            }`}
          >
            <Upload className="h-10 w-10 mx-auto mb-3 text-muted-foreground" aria-hidden="true" />
            <p className="font-medium">{t('upload.dragDrop')}</p>
            <p className="text-app text-muted-foreground mt-1">{t('upload.orClick')}</p>
            <p className="text-annot text-muted-foreground mt-2">{t('upload.supportedTypes')}</p>
          </label>
        )}
      </div>

      {/* Metadata fields */}
      <div className="grid gap-4">
        <div>
          <label htmlFor="doc-category" className="text-app font-medium">
            {t('upload.category')}
          </label>
          <select
            id="doc-category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="mt-1 w-full rounded-md border border-input bg-background px-3 py-2 text-app"
          >
            {CATEGORIES.map((cat) => (
              <option key={cat.value} value={cat.value}>
                {t(`categories.${cat.labelKey}`)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="doc-description" className="text-app font-medium">
            {t('upload.description')}
          </label>
          <textarea
            id="doc-description"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={t('upload.descriptionPlaceholder')}
            rows={2}
            className="mt-1 w-full rounded-md border border-input bg-background px-3 py-2 text-app"
          />
        </div>

        <div>
          <label htmlFor="doc-tags" className="text-app font-medium">
            {t('upload.tags')}
          </label>
          <Input
            id="doc-tags"
            type="text"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder={t('upload.tagsPlaceholder')}
            className="mt-1"
          />
        </div>

        <div>
          <label htmlFor="doc-expiry" className="text-app font-medium">
            {t('upload.expiryDate')}
          </label>
          <Input
            id="doc-expiry"
            type="date"
            value={expiryDate}
            onChange={(e) => setExpiryDate(e.target.value)}
            className="mt-1"
          />
        </div>
      </div>

      {/* Error display */}
      {error && (
        <ErrorState title={t('upload.failedTitle')} description={error} className="py-4" />
      )}

      {/* Actions */}
      <div className="flex justify-end gap-2 pt-2">
        {onCancel && (
          <Button type="button" variant="outline" onClick={onCancel} disabled={uploading}>
            {t('upload.cancel')}
          </Button>
        )}
        <Button
          type="button"
          onClick={handleUpload}
          disabled={!file || uploading}
          className="gap-2"
        >
          {uploading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              {t('upload.uploading')}
            </>
          ) : (
            <>
              <Upload className="w-4 h-4" aria-hidden="true" />
              {t('upload.uploadButton')}
            </>
          )}
        </Button>
      </div>
    </div>
  );
}

import type { PropertyMapPoint } from '@/components/search/property-map-utils';

/** The strings a listing's popup is made of, read from the catalogue by the map. */
export interface ListingPopupCopy {
  title: string;
  where: string;
  price: string;
  details: string;
  href: string;
}

/**
 * The popup of one listing: its name, its place, its price and the way in.
 *
 * It is a DOM node and not a string: a title comes from a dataset, and text
 * that is set as text cannot carry markup into the page.
 */
export function listingPopup(
  point: PropertyMapPoint,
  copy: ListingPopupCopy,
  navigate: (href: string) => void
): HTMLDivElement {
  const content = document.createElement('div');
  content.className = 'flex flex-col gap-1 text-app leading-5';

  const line = (className: string, text: string) => {
    const node = document.createElement('div');
    node.className = className;
    node.textContent = text;
    content.appendChild(node);
  };
  line('font-mono font-semibold', copy.price);
  line('font-medium', copy.title);
  line('text-annot text-muted-foreground', copy.where);

  if (point.id) {
    const link = document.createElement('a');
    link.href = copy.href;
    link.className = 'mt-1 inline-block font-medium underline underline-offset-4';
    link.textContent = copy.details;
    link.addEventListener('click', (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      navigate(copy.href);
    });
    content.appendChild(link);
  }
  return content;
}

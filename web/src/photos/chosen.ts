import { isPhotoName } from './photo.ts';

const oneOrTheOther = 'Choose one PDF, or photos of the pages, but not both.';
const onePdf = 'Suro takes one PDF at a time. Choose one of them.';

export function isPdfName(name: string): boolean {
  return name.toLowerCase().endsWith('.pdf');
}

/**
 * Why Suro cannot take these files together, or null. One file of another type is no problem yet
 * when the form has no photos: it stays in the box, and the form refuses it.
 */
export function problemOfChoice(files: Array<File>, hasPhotos: boolean): string | null {
  const others = files.filter((file) => !isPhotoName(file.name) && !isPdfName(file.name));
  if (others.length > 0 && (files.length > 1 || hasPhotos)) {
    const names = new Intl.ListFormat('en').format(others.map((file) => file.name));
    return `Suro cannot open ${names}. Choose a PDF, or JPG, PNG, or WebP photos.`;
  }
  const pdfs = files.filter((file) => isPdfName(file.name)).length;
  if (pdfs > 0 && pdfs < files.length) {
    return oneOrTheOther;
  }
  return pdfs > 1 ? onePdf : null;
}

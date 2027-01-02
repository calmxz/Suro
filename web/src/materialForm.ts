import { isPdfName } from './photos/chosen.ts';

// The server's limit and messages. The server is the real check: this one only answers fast.
const sizeLimit = 25 * 1024 * 1024;
const tooLargeFile = 'This file is larger than 25 MB. Choose a file of 25 MB or less.';
const tooLongText = 'This text is larger than 25 MB. Paste a shorter text.';
const notAFileName =
  'Suro cannot open this type of file. Choose a PDF, or JPG, PNG, or WebP photos, or paste the text.';

export function countWords(text: string): number {
  return text.split(/\s+/).filter((word) => word !== '').length;
}

/** The problem of a file or a text. The server checks the content: this only answers fast. */
export function problemOf(file: File | null, text: string): string | null {
  if (file === null) {
    return new TextEncoder().encode(text).length > sizeLimit ? tooLongText : null;
  }
  if (!isPdfName(file.name)) {
    return notAFileName;
  }
  return file.size > sizeLimit ? tooLargeFile : null;
}

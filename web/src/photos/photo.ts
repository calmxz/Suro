export type Warning = 'blurry' | 'dark' | 'small';

/** A photo that is ready for Suro. */
export interface PagePhoto {
  id: string;
  /** The name of the file that the learner chose. */
  name: string;
  /** A JPEG with the rotation fixed, at most `longestSide` pixels long. */
  data: Blob;
  /** The address of the picture on this page, until `URL.revokeObjectURL`. */
  url: string;
  warnings: Array<Warning>;
}

const longestSide = 2000;
// The three limits are estimates: #102 measures them on real photos.
const smallSide = 1000;
// The mean brightness of a photo, from 0 to 255. Paper in poor light has about 140.
const darkBelow = 70;
// How strong the edges are against the contrast of the photo. In a test on 2026-12-28, photos that
// the OCR read had 0.043 or more, and photos that it could not read 0.012 or less.
const blurryBelow = 0.025;
const measuredSide = 1500;

export const photoTypes = ['.jpg', '.jpeg', '.png', '.webp'];

export function isPhotoName(name: string): boolean {
  return photoTypes.some((type) => name.toLowerCase().endsWith(type));
}

/** The picture on a canvas whose longest side has at most this many pixels. */
function drawn(picture: ImageBitmap, side: number): CanvasRenderingContext2D {
  const scale = Math.min(1, side / Math.max(picture.width, picture.height));
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(picture.width * scale));
  canvas.height = Math.max(1, Math.round(picture.height * scale));
  const context = canvas.getContext('2d');
  if (context === null) {
    throw new Error('This browser cannot draw a photo.');
  }
  // A transparent part of a PNG is white, as paper is.
  context.fillStyle = '#fff';
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingQuality = 'high';
  context.drawImage(picture, 0, 0, canvas.width, canvas.height);
  return context;
}

function variance(values: Float32Array): number {
  let sum = 0;
  let squares = 0;
  for (const value of values) {
    sum += value;
    squares += value * value;
  }
  const mean = sum / values.length;
  return squares / values.length - mean * mean;
}

function warningsOf(picture: ImageBitmap): Array<Warning> {
  const context = drawn(picture, measuredSide);
  const { width, height } = context.canvas;
  const { data } = context.getImageData(0, 0, width, height);
  const gray = new Float32Array(width * height);
  let sum = 0;
  for (let n = 0; n < gray.length; n += 1) {
    // By index, because an array for each pixel makes a photo slow.
    const red = data[4 * n] ?? 0;
    const green = data[4 * n + 1] ?? 0;
    const blue = data[4 * n + 2] ?? 0;
    gray[n] = 0.299 * red + 0.587 * green + 0.114 * blue;
    sum += gray[n] ?? 0;
  }
  // The difference of each pixel from its four neighbors: a sharp edge gives a large one.
  const edges = new Float32Array(Math.max(1, (width - 2) * (height - 2)));
  const at = (n: number) => gray[n] ?? 0;
  let next = 0;
  for (let y = 1; y < height - 1; y += 1) {
    for (let x = 1; x < width - 1; x += 1) {
      const n = y * width + x;
      edges[next] = 4 * at(n) - at(n - 1) - at(n + 1) - at(n - width) - at(n + width);
      next += 1;
    }
  }
  const contrast = variance(gray);
  const warnings: Array<Warning> = [];
  if (contrast === 0 || variance(edges) / contrast < blurryBelow) {
    warnings.push('blurry');
  }
  if (sum / gray.length < darkBelow) {
    warnings.push('dark');
  }
  if (Math.max(picture.width, picture.height) < smallSide) {
    warnings.push('small');
  }
  return warnings;
}

/** The photo with its rotation fixed and its size reduced. It throws when nobody can open it. */
export async function prepared(file: File): Promise<PagePhoto> {
  const picture = await createImageBitmap(file, { imageOrientation: 'from-image' });
  try {
    const { canvas } = drawn(picture, longestSide);
    const data = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob(resolve, 'image/jpeg', 0.85);
    });
    if (data === null) {
      throw new Error('This browser cannot save a photo.');
    }
    return {
      id: crypto.randomUUID(),
      name: file.name,
      data,
      url: URL.createObjectURL(data),
      warnings: warningsOf(picture),
    };
  } finally {
    picture.close();
  }
}

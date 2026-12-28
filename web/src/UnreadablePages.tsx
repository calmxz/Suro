import type { Material, UnreadablePage } from './api.ts';

const reasons: Record<UnreadablePage['reason'], string> = {
  picture: 'a page with almost no text that Suro can read, such as a diagram or a blurry photo',
  broken_text: 'text that Suro cannot read',
};

/** "page 2", "pages 2 and 5", or "pages 2, 3, and 5". */
export function pageNames(pages: Array<number>): string {
  const numbers = new Intl.ListFormat('en').format(pages.map(String));
  return `${pages.length === 1 ? 'page' : 'pages'} ${numbers}`;
}

/** The pages that Suro could not read, and what the learner can do about them. */
export function UnreadablePages({
  material,
  message,
  onContinue,
}: {
  material: Material;
  message: string | undefined;
  onContinue: (useAsPictures: boolean) => void;
}) {
  const hasPictures = material.unreadable_pages.some((page) => page.reason === 'picture');
  const broken = material.unreadable_pages.filter((page) => page.reason === 'broken_text');
  return (
    <section aria-labelledby="unreadable-pages">
      <h2 id="unreadable-pages">Suro could not read some pages</h2>
      <ul>
        {material.unreadable_pages.map((page) => (
          <li key={page.number}>
            Page {page.number}: {reasons[page.reason]}.
          </li>
        ))}
      </ul>
      <p>
        If a page is blurry or its text is broken, give a clearer file, clearer photos, or the text
        of the whole material in the form above.
      </p>
      {hasPictures && (
        <p>
          If a page shows a diagram or a picture that you want to learn, use it as a picture. Suro
          then looks at the picture, but it cannot check what it reads there against a text.
          {broken.length > 0 &&
            ` Suro still leaves out ${pageNames(broken.map((page) => page.number))}, because of the broken text.`}
        </p>
      )}
      {material.has_readable_pages && (
        <p>Without these pages, Suro does not teach or check what is on them.</p>
      )}
      {hasPictures && (
        <button type="button" onClick={() => onContinue(true)}>
          {broken.length > 0 ? 'Use the other pages as pictures' : 'Use these pages as pictures'}
        </button>
      )}{' '}
      {material.has_readable_pages && (
        <button type="button" onClick={() => onContinue(false)}>
          Continue without these pages
        </button>
      )}
      {message !== undefined && <p role="alert">{message}</p>}
    </section>
  );
}

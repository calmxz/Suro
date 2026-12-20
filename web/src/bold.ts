/** A part of a text: plain, or bold. */
type Part = { text: string; bold: boolean };

// A closed pair of double asterisks. Stricter than markdown on purpose: no letter, accent, digit, or
// asterisk touches the marks from outside, so that `2**31 and 2**63` stays as typed. The text
// between the marks has no asterisk and no line break, and no space next to a mark.
const boldPair =
  /(?<![\p{L}\p{M}\p{N}*])\*\*(?=\S)([^*\n\r\v\f\u0085\u2028\u2029]+)(?<=\S)\*\*(?![\p{L}\p{M}\p{N}*])/gu;

/** The plain and bold parts of a text, in order. Only the marks of the bold pairs are gone. */
export function boldParts(text: string): Array<Part> {
  const parts: Array<Part> = [];
  let start = 0;
  for (const match of text.matchAll(boldPair)) {
    if (match.index > start) {
      parts.push({ text: text.slice(start, match.index), bold: false });
    }
    parts.push({ text: match[1], bold: true });
    start = match.index + match[0].length;
  }
  if (start < text.length) {
    parts.push({ text: text.slice(start), bold: false });
  }
  return parts;
}

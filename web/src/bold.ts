// A closed pair of double asterisks. Stricter than markdown on purpose: no letter, digit, or
// asterisk touches the marks from outside, so that `2**31 and 2**63` stays as typed. The text
// between the marks has no asterisk and no line break, and no space next to a mark.
//
// In a stream, a closing mark at the end of the text counts as closed. If a letter, a digit, or
// an asterisk comes next, the bold part turns plain again. The owner keeps this (2026-12-20).
const boldPair =
  /(?<![\p{L}\p{N}*])\*\*(?=\S)([^*\n\r\v\f\u0085\u2028\u2029]+)(?<=\S)\*\*(?![\p{L}\p{N}*])/gu;

/**
 * The parts of a text, plain and bold in turn: the parts at odd indexes are bold. Only the marks
 * of the bold pairs are gone.
 */
export function boldParts(text: string): Array<string> {
  return text.split(boldPair);
}

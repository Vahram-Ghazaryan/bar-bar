/**
 * Validates that transcribed text contains only Armenian letters,
 * Armenian/standard punctuation, digits, and whitespace.
 * Rejects any non-Armenian script characters (e.g., Latin) or unexpected symbols.
 */
const ALLOWED_ARMENIAN_TEXT_REGEX =
  /^[\u0531-\u0556\u0561-\u0587\uFB13-\uFB17\u0559-\u055F\u0589\u058A0-9\s.,!?;:\-–—'"«»()…]*$/;

export const NON_ARMENIAN_SYMBOL_ERROR =
  "Սխալ․ սղագրված տեքստը պարունակում է ոչ հայատառ սիմվոլներ։";

export function isArmenianOnlyText(text: string): boolean {
  if (!text) return true;
  return ALLOWED_ARMENIAN_TEXT_REGEX.test(text);
}

export function hasNonArmenianSymbol(text: string): boolean {
  return !isArmenianOnlyText(text);
}

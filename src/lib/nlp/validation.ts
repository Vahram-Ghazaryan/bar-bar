/**
 * Validates that transcribed text contains only Armenian letters,
 * Armenian/standard punctuation, digits, and whitespace.
 * Rejects any non-Armenian script characters (e.g., Latin) or unexpected symbols,
 * while allowing explicitly protected special terms (brands/technologies).
 */
const ALLOWED_ARMENIAN_TEXT_REGEX =
  /^[\u0531-\u0556\u0561-\u0587\uFB13-\uFB17\u0559-\u055F\u0589\u058A0-9\s.,!?;:\-–—'"«»()…]*$/;

export const NON_ARMENIAN_SYMBOL_ERROR =
  "Սխալ․ սղագրված տեքստը պարունակում է ոչ հայատառ սիմվոլներ։";

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function stripAllowedSpecialTerms(text: string, allowedTerms?: Iterable<string>): string {
  if (!allowedTerms) return text;
  let cleaned = text;
  for (const term of allowedTerms) {
    const trimmed = term.trim();
    if (!trimmed) continue;
    const pattern = new RegExp(`(^|[^\\p{L}\\p{N}])${escapeRegExp(trimmed)}(?=$|[^\\p{L}\\p{N}])`, "giu");
    cleaned = cleaned.replace(pattern, "$1");
  }
  return cleaned;
}

export function isArmenianOnlyText(text: string, allowedTerms?: Iterable<string>): boolean {
  if (!text) return true;
  const target = stripAllowedSpecialTerms(text, allowedTerms);
  return ALLOWED_ARMENIAN_TEXT_REGEX.test(target);
}

export function hasNonArmenianSymbol(text: string, allowedTerms?: Iterable<string>): boolean {
  return !isArmenianOnlyText(text, allowedTerms);
}

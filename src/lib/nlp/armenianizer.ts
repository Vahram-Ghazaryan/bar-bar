import { splitStemSuffix, getStemSuffixCandidates, inflectArmenianLemma } from "./morphology";

export interface ArmenianizationReplacement {
  spanId: string;
  originalToken: string;
  replacedWith: string;
  lemma: string;
  stem: string;
  suffix: string;
  startIndex: number;
  endIndex: number;
  confidence: number;
  category: string;
  state: "applied" | "reverted" | "customized";
}

export interface ArmenianizationResult {
  rawText: string;
  displayText: string;
  replacements: ArmenianizationReplacement[];
}

export type GlossaryMap = Record<string, { lemma: string; category?: string; confidence?: number }>;

export function processArmenianization(
  text: string,
  options: {
    enabled?: boolean;
    customGlossary?: GlossaryMap;
    specialTerms?: Set<string>;
    protectedTerms?: Set<string>;
  } = {}
): ArmenianizationResult {
  if (options.enabled === false || !text.trim()) {
    return { rawText: text, displayText: text, replacements: [] };
  }

  const glossary: GlossaryMap = {};
  for (const [k, v] of Object.entries(options.customGlossary || {})) {
    const normalizedKey = k.trim().toLowerCase();
    if (normalizedKey) {
      glossary[normalizedKey] = v;
    }
  }

  const rawSpecial = options.specialTerms || options.protectedTerms || new Set<string>();
  const specialSet = new Set(Array.from(rawSpecial).map((t) => t.trim().toLowerCase()).filter(Boolean));

  const replacements: ArmenianizationReplacement[] = [];
  const words = text.split(/(\s+)/);
  let charCursor = 0;
  const processedSegments: string[] = [];

  for (const part of words) {
    if (/^\s+$/.test(part)) {
      processedSegments.push(part);
      charCursor += part.length;
      continue;
    }

    const punctMatch = part.match(/([,\.։\?!;]+)$/);
    const trailingPunct = punctMatch ? punctMatch[1] : "";
    const coreToken = punctMatch ? part.slice(0, punctMatch.index) : part;

    const lowerCore = coreToken.toLowerCase().replace(/[^\p{L}\p{N}.-]/gu, "");
    const { stem, suffix } = splitStemSuffix(coreToken);
    const stemLower = stem.toLowerCase().replace(/[^\p{L}\p{N}.-]/gu, "");

    if (!coreToken || specialSet.has(lowerCore) || specialSet.has(stemLower)) {
      processedSegments.push(part);
      charCursor += part.length;
      continue;
    }

    let entry = glossary[lowerCore];
    let matchedStem = coreToken;
    let matchedSuffix = "";
    if (!entry) {
      for (const cand of getStemSuffixCandidates(coreToken)) {
        const candLower = cand.stem.toLowerCase().replace(/[^\p{L}\p{N}.-]/gu, "");
        if (glossary[candLower]) {
          entry = glossary[candLower];
          matchedStem = cand.stem;
          matchedSuffix = cand.suffix;
          break;
        }
      }
    }

    if (entry) {
      const inflected = inflectArmenianLemma(entry.lemma, matchedSuffix);
      const replacementText = inflected + trailingPunct;
      const spanId = `span-${Math.random().toString(36).substring(2, 9)}`;

      replacements.push({
        spanId,
        originalToken: part,
        replacedWith: replacementText,
        lemma: entry.lemma,
        stem: matchedStem,
        suffix: matchedSuffix,
        startIndex: charCursor,
        endIndex: charCursor + replacementText.length,
        confidence: entry.confidence || 0.92,
        category: entry.category || "general",
        state: "applied",
      });

      processedSegments.push(replacementText);
      charCursor += replacementText.length;
    } else {
      processedSegments.push(part);
      charCursor += part.length;
    }
  }

  return {
    rawText: text,
    displayText: processedSegments.join(""),
    replacements,
  };
}

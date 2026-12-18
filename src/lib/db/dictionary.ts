import { Op } from "sequelize";
import { GlossaryTerm, SpecialTerm } from "./models";
import { seedDatabaseIfEmpty } from "./seed";
import type { GlossaryMap } from "@/lib/nlp/armenianizer";

export interface LoadedDictionary {
  glossaryMap: GlossaryMap;
  specialTerms: string[];
}

/**
 * Loads system + user-specific glossary and special terms from PostgreSQL.
 */
export async function loadDictionaryForUser(userId?: string | null): Promise<LoadedDictionary> {
  await seedDatabaseIfEmpty();

  const ownerFilter = userId
    ? { [Op.or]: [{ isSystem: true }, { userId }, { userId: null }] }
    : { [Op.or]: [{ isSystem: true }, { userId: null }] };

  const [glossaryRows, specialRows] = await Promise.all([
    GlossaryTerm.findAll({
      where: ownerFilter,
      order: [["isSystem", "DESC"], ["foreignStem", "ASC"]],
    }),
    SpecialTerm.findAll({
      where: ownerFilter,
      order: [["isSystem", "DESC"], ["term", "ASC"]],
    }),
  ]);

  const glossaryMap: GlossaryMap = {};
  for (const row of glossaryRows) {
    const stem = (row.foreignStem || "").trim().toLowerCase();
    if (!stem) continue;
    // User-defined terms (isSystem=false) override system terms because system rows come first
    glossaryMap[stem] = {
      lemma: row.armenianLemma.trim(),
      category: row.category || "general",
      confidence: row.confidence ?? 0.95,
    };
  }

  const specialSet = new Set<string>();
  for (const row of specialRows) {
    const term = (row.term || "").trim();
    if (term) specialSet.add(term);
  }

  return {
    glossaryMap,
    specialTerms: Array.from(specialSet),
  };
}

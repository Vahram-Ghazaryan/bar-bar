import { GlossaryTerm, SpecialTerm, syncDatabase } from "./models";
import expandedDictionary from "./migrations/001_expanded_dictionary.json";

export async function seedDatabaseIfEmpty() {
  await syncDatabase();

  const glossaryCount = await GlossaryTerm.count();
  if (glossaryCount === 0) {
    await GlossaryTerm.bulkCreate(
      expandedDictionary.glossary.map((item) => ({
        ...item,
        foreignStem: item.foreignStem.trim().toLowerCase(),
        isSystem: true,
      }))
    );
  }

  const specialCount = await SpecialTerm.count();
  if (specialCount === 0) {
    await SpecialTerm.bulkCreate(
      expandedDictionary.specialTerms.map((item) => ({
        ...item,
        isSystem: true,
      }))
    );
  }
}

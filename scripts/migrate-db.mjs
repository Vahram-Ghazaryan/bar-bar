#!/usr/bin/env node

/**
 * BarBar PostgreSQL Dictionary Migration Runner
 * Applies idempotent migrations to glossary_terms and special_terms
 * and records applied migrations in schema_migrations.
 */

import { Sequelize, DataTypes } from "sequelize";
import fs from "fs";
import path from "path";

// Load .env if present
try {
  const envPath = path.join(process.cwd(), ".env");
  if (fs.existsSync(envPath)) {
    const lines = fs.readFileSync(envPath, "utf-8").split("\n");
    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed && !trimmed.startsWith("#")) {
        const [k, ...v] = trimmed.split("=");
        if (k && v.length) {
          process.env[k.trim()] = v.join("=").trim().replace(/^["']|["']$/g, "");
        }
      }
    }
  }
} catch {}

const databaseUrl =
  process.env.DATABASE_URL ||
  `postgres://${process.env.DB_USER || process.env.USER || "postgres"}:${process.env.DB_PASSWORD || ""}@${process.env.DB_HOST || "localhost"}:${process.env.DB_PORT || "5432"}/${process.env.DB_NAME || "barbar"}`;

const isSsl =
  databaseUrl.includes("neon.tech") ||
  databaseUrl.includes("sslmode=require") ||
  process.env.DB_SSL === "true";

const sequelize = new Sequelize(databaseUrl, {
  dialect: "postgres",
  logging: false,
  dialectOptions: isSsl
    ? {
        ssl: {
          require: true,
          rejectUnauthorized: false,
        },
      }
    : {},
});

const SchemaMigration = sequelize.define(
  "SchemaMigration",
  {
    name: { type: DataTypes.STRING(255), primaryKey: true },
    appliedAt: { type: DataTypes.DATE, defaultValue: DataTypes.NOW },
  },
  { tableName: "schema_migrations", timestamps: false }
);

const GlossaryTerm = sequelize.define(
  "GlossaryTerm",
  {
    id: { type: DataTypes.UUID, defaultValue: DataTypes.UUIDV4, primaryKey: true },
    userId: { type: DataTypes.UUID, allowNull: true },
    foreignStem: { type: DataTypes.STRING(128), allowNull: false },
    armenianLemma: { type: DataTypes.STRING(128), allowNull: false },
    category: { type: DataTypes.STRING(64), defaultValue: "general" },
    confidence: { type: DataTypes.FLOAT, defaultValue: 0.95 },
    isSystem: { type: DataTypes.BOOLEAN, defaultValue: false },
  },
  { tableName: "glossary_terms", timestamps: true, updatedAt: false }
);

const SpecialTerm = sequelize.define(
  "SpecialTerm",
  {
    id: { type: DataTypes.UUID, defaultValue: DataTypes.UUIDV4, primaryKey: true },
    userId: { type: DataTypes.UUID, allowNull: true },
    term: { type: DataTypes.STRING(128), allowNull: false },
    category: { type: DataTypes.STRING(64), defaultValue: "brand" },
    isSystem: { type: DataTypes.BOOLEAN, defaultValue: false },
  },
  { tableName: "special_terms", timestamps: true, updatedAt: false }
);

async function run() {
  console.log("[BarBar Migrate] Connecting to PostgreSQL...");
  await sequelize.authenticate();
  await sequelize.sync();

  const migrationName = "001_expanded_dictionary";
  const existingMigration = await SchemaMigration.findByPk(migrationName);
  if (existingMigration && !process.argv.includes("--force")) {
    console.log(`[BarBar Migrate] Migration '${migrationName}' already applied at ${existingMigration.appliedAt}.`);
    await sequelize.close();
    return;
  }

  const seedPath = path.join(process.cwd(), "src/lib/db/migrations/001_expanded_dictionary.json");
  const payload = JSON.parse(fs.readFileSync(seedPath, "utf-8"));

  let glossaryInserted = 0;
  let glossaryUpdated = 0;
  for (const item of payload.glossary) {
    const stem = item.foreignStem.trim().toLowerCase();
    const existing = await GlossaryTerm.findOne({
      where: { foreignStem: stem, isSystem: true },
    });
    if (existing) {
      await existing.update({
        armenianLemma: item.armenianLemma.trim(),
        category: item.category || "general",
        confidence: item.confidence ?? 0.95,
      });
      glossaryUpdated++;
    } else {
      await GlossaryTerm.create({
        foreignStem: stem,
        armenianLemma: item.armenianLemma.trim(),
        category: item.category || "general",
        confidence: item.confidence ?? 0.95,
        isSystem: true,
      });
      glossaryInserted++;
    }
  }

  let specialInserted = 0;
  for (const item of payload.specialTerms) {
    const termVal = item.term.trim();
    const existing = await SpecialTerm.findOne({
      where: { term: termVal, isSystem: true },
    });
    if (!existing) {
      await SpecialTerm.create({
        term: termVal,
        category: item.category || "brand",
        isSystem: true,
      });
      specialInserted++;
    }
  }

  if (existingMigration) {
    await existingMigration.update({ appliedAt: new Date() });
  } else {
    await SchemaMigration.create({ name: migrationName, appliedAt: new Date() });
  }

  console.log(
    `[BarBar Migrate] ✓ Applied '${migrationName}': ` +
      `glossary (+${glossaryInserted} inserted, ${glossaryUpdated} updated), ` +
      `special_terms (+${specialInserted} inserted).`
  );
  await sequelize.close();
}

run().catch((err) => {
  console.error("[BarBar Migrate] Migration failed:", err);
  process.exit(1);
});

// Generate TypeScript types from the backend's OpenAPI schema artifact (API-1; `05` P17).
//
//   node scripts/generate-api.mjs          write src/api/schema.d.ts
//   node scripts/generate-api.mjs --check  exit 1 and name the file if the committed output has drifted
//
// The generator is openapi-typescript, pinned in package-lock.json (delegated, DOC-2; `05` D1). The output is
// deterministic: the same schema always produces the same bytes.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const schemaPath = path.resolve(
  process.env.CONCORD_SCHEMA ?? path.join(root, "..", "backend", "src", "concord", "openapi.json"),
);
const outputPath = path.resolve(process.env.CONCORD_TYPES_OUT ?? path.join(root, "src", "api", "schema.d.ts"));

const header =
  "// Generated from the Concord OpenAPI schema by scripts/generate-api.mjs. Do not edit by hand.\n\n";

async function render() {
  const schema = JSON.parse(fs.readFileSync(schemaPath, "utf8"));
  const ast = await openapiTS(schema, { alphabetize: true });
  return header + astToString(ast);
}

const generated = await render();

if (process.argv.includes("--check")) {
  const committed = fs.existsSync(outputPath) ? fs.readFileSync(outputPath, "utf8") : null;
  if (committed !== generated) {
    console.error(`Generated API types are out of date: ${path.relative(root, outputPath)}`);
    console.error("Run `npm run api:generate` and commit the result.");
    process.exit(1);
  }
  console.log(`${path.relative(root, outputPath)} is up to date.`);
} else {
  fs.writeFileSync(outputPath, generated);
  console.log(`Wrote ${path.relative(root, outputPath)}.`);
}

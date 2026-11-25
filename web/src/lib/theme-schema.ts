/**
 * The browser half of the bio theme contract.
 *
 * The API exports its Pydantic model to `theme.schema.json` (TASK-BIO-03),
 * and this module builds the zod mirror from that document: the preset ids,
 * the token enums and the colour pattern are read, never retyped. A preset
 * added on the server therefore cannot be unknown to the editor.
 *
 * The exported document is checked for staleness by
 * `tests/test_bio_themes.py`, so `uv run poe theme-schema` is the only way
 * it changes.
 */
import { z } from "zod";

import themeSchemaJson from "./theme.schema.json";

type SchemaNode = {
  enum?: string[];
  pattern?: string;
  default?: string;
  anyOf?: SchemaNode[];
  properties?: Record<string, SchemaNode>;
  $defs?: Record<string, SchemaNode>;
};

const schema = themeSchemaJson as unknown as SchemaNode;

/** The first enum in a node, unwrapping the `anyOf` Pydantic emits for null. */
function literals(node: SchemaNode | undefined, field: string): [string, ...string[]] {
  if (!node) {
    throw new Error(`theme schema has no ${field}`);
  }

  if (node.enum && node.enum.length > 0) {
    return node.enum as [string, ...string[]];
  }

  for (const option of node.anyOf ?? []) {
    if (option.enum && option.enum.length > 0) {
      return option.enum as [string, ...string[]];
    }
  }

  throw new Error(`theme schema has no enum for ${field}`);
}

function property(definition: string, field: string): SchemaNode {
  const node = schema.$defs?.[definition]?.properties?.[field];

  if (!node) {
    throw new Error(`theme schema has no ${definition}.${field}`);
  }

  return node;
}

function hexPattern(): RegExp {
  const pattern = property("ColorOverride", "bg").pattern;

  if (!pattern) {
    throw new Error("theme schema has no colour pattern");
  }

  return new RegExp(pattern);
}

const HEX_MESSAGE = "Use a six digit hex colour, for example #0F172A.";

const presetIds = literals(schema.properties?.preset, "preset");
const defaultPreset = schema.properties?.preset?.default ?? presetIds[0];
const hex = hexPattern();

const backgroundTypes = literals(property("BackgroundOverride", "type"), "background.type");
const buttonStyles = literals(property("ButtonOverride", "style"), "button.style");
const buttonRadii = literals(property("ButtonOverride", "radius"), "button.radius");
const buttonShadows = literals(property("ButtonOverride", "shadow"), "button.shadow");
const fonts = literals(property("ThemeOverrides", "font"), "font");

export const BIO_THEME_PRESETS = presetIds;

export const backgroundOverrideSchema = z
  .object({
    type: z.enum(backgroundTypes).default("solid"),
    from: z.string().regex(hex, HEX_MESSAGE),
    to: z.string().regex(hex, HEX_MESSAGE).nullable().optional(),
  })
  .strict()
  .refine((value) => value.type !== "gradient" || Boolean(value.to), {
    message: "A gradient background needs both from and to.",
    path: ["to"],
  });

export const buttonOverrideSchema = z
  .object({
    style: z.enum(buttonStyles).nullable().optional(),
    radius: z.enum(buttonRadii).nullable().optional(),
    shadow: z.enum(buttonShadows).nullable().optional(),
  })
  .strict();

export const colorOverrideSchema = z
  .object({
    bg: z.string().regex(hex, HEX_MESSAGE).nullable().optional(),
    button_bg: z.string().regex(hex, HEX_MESSAGE).nullable().optional(),
    button_text: z.string().regex(hex, HEX_MESSAGE).nullable().optional(),
    text: z.string().regex(hex, HEX_MESSAGE).nullable().optional(),
    accent: z.string().regex(hex, HEX_MESSAGE).nullable().optional(),
  })
  .strict();

export const themeOverridesSchema = z
  .object({
    background: backgroundOverrideSchema.nullable().optional(),
    button: buttonOverrideSchema.nullable().optional(),
    colors: colorOverrideSchema.nullable().optional(),
    font: z.enum(fonts).nullable().optional(),
  })
  .strict();

export const bioThemeSchema = z
  .object({
    preset: z.enum(presetIds).default(defaultPreset),
    overrides: themeOverridesSchema.default({}),
  })
  .strict();

export type BioTheme = z.infer<typeof bioThemeSchema>;
export type ThemeOverrides = z.infer<typeof themeOverridesSchema>;

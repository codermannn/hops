import { defineCollection } from 'astro:content';
import { docsLoader, i18nLoader } from '@astrojs/starlight/loaders';
import { docsSchema, i18nSchema } from '@astrojs/starlight/schema';

export const collections = {
  docs: defineCollection({ loader: docsLoader(), schema: docsSchema() }),
  // Declared so Starlight stops warning that the collection is missing; the site has no custom UI strings.
  i18n: defineCollection({ loader: i18nLoader(), schema: i18nSchema() }),
};

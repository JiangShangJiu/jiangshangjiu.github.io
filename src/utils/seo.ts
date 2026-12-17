/* global URL */
import { SITE, type Locale } from '../config';
import { alternates, withBase } from '../i18n/utils';

export type JsonLdNode = Record<string, unknown>;
export type JsonLdPayload = JsonLdNode | JsonLdNode[];

export interface SeoMeta {
  title: string;
  description: string;
  canonical: string;
  ogImage: string;
  type: 'website' | 'article';
  publishedTime?: string;
  modifiedTime?: string;
  tags?: string[];
  locale: Locale;
  /** Override og:locale (e.g. 'en_US' for Phase 1 English routes). */
  ogLocale?: string;
  /** Explicit hreflang alternate entries (used by paired ZH/EN pages). */
  alternateHreflangs?: Array<{ locale: string; href: string }>;
  hreflangs: ReturnType<typeof alternates>;
  /**
   * When `true`, the SEO component emits
   * `<meta name="robots" content="noindex, nofollow">`.
   * Set automatically for unlisted posts/pages when
   * `unlistedHideFromSeo` is `true` (the default).
   */
  noindex?: boolean;
  /** Optional JSON-LD structured data payload. */
  jsonLd?: JsonLdPayload;
}

interface BuildSeoArgs {
  title?: string;
  description?: string;
  pathWithoutLocale: string;
  fullPath: string;
  locale: Locale;
  ogImage?: string;
  type?: 'website' | 'article';
  publishedTime?: Date;
  modifiedTime?: Date;
  tags?: string[];
  /**
   * Restrict hreflang alternates to a subset of locales. Used on post
   * pages where a translation may be missing.
   */
  availableLocales?: readonly Locale[];
  /** Emit `<meta name="robots" content="noindex, nofollow">`. */
  noindex?: boolean;
  /** Optional JSON-LD structured data payload. */
  jsonLd?: JsonLdPayload;
  /** Override og:locale (e.g. 'en_US'). */
  ogLocale?: string;
  /** Optional explicit hreflang alternate links. */
  alternateHreflangs?: Array<{ locale: string; href: string }>;
}

/** Build the SEO data block consumed by `<SEO />`. */
export function buildSeo(args: BuildSeoArgs): SeoMeta {
  return {
    title: args.title && args.title !== SITE.title ? `${args.title} — ${SITE.title}` : SITE.title,
    description: args.description ?? SITE.description,
    canonical: new URL(args.fullPath, SITE.url).toString(),
    ogImage: new URL(withBase(args.ogImage ?? SITE.defaultOgImage), SITE.url).toString(),
    type: args.type ?? 'website',
    publishedTime: args.publishedTime?.toISOString(),
    modifiedTime: args.modifiedTime?.toISOString(),
    tags: args.tags,
    locale: args.locale,
    ogLocale: args.ogLocale,
    alternateHreflangs: args.alternateHreflangs,
    hreflangs: alternates(args.pathWithoutLocale, args.availableLocales),
    noindex: args.noindex,
    jsonLd: args.jsonLd,
  };
}

import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const PROJECTS_DIR = path.join(ROOT, 'src/content/projects');
const POSTS_DIR = path.join(ROOT, 'src/content/posts/zh');
const RESEARCH_DIR = path.join(ROOT, 'src/content/research');
const PUBLIC_DIR = path.join(ROOT, 'public');

interface GeneratorMetrics {
  generator: {
    file: string;
    sha256: string;
  };
}

interface ContactMetrics extends GeneratorMetrics {
  methods: {
    baseline: { verdict: string };
    energy_tank: {
      verdict: string;
      min_valve_gain: number;
      valve_throttle_steps: number;
    };
  };
}

interface BridgeMetrics extends GeneratorMetrics {
  methods: {
    guarded: {
      max_envelope_violation_mm: number;
      clamped_or_rejected_chunks: number;
    };
  };
}

interface DualArmProvenance {
  packager_sha256: string;
}

function sha256File(relPath: string): string {
  const bytes = fs.readFileSync(path.join(ROOT, relPath));
  return createHash('sha256').update(bytes).digest('hex');
}

function walkFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...walkFiles(full));
    } else if (entry.isFile()) {
      out.push(full);
    }
  }
  return out;
}

function readJson<T>(relPath: string): T {
  const text = fs.readFileSync(path.join(ROOT, relPath), 'utf-8');
  return JSON.parse(text) as T;
}

function collectSlugs(dir: string): Set<string> {
  const slugs = new Set<string>();
  for (const full of walkFiles(dir)) {
    if (!/\.(md|mdx)$/i.test(full)) continue;
    const rel = path
      .relative(dir, full)
      .replace(/\\/g, '/')
      .replace(/\.(md|mdx)$/i, '');
    slugs.add(rel);
  }
  return slugs;
}

const PROJECT_FILES = fs
  .readdirSync(PROJECTS_DIR)
  .filter((name) => /\.(md|mdx)$/i.test(name))
  .sort();

const POST_SLUGS = collectSlugs(POSTS_DIR);
const PROJECT_SLUGS = collectSlugs(PROJECTS_DIR);
const RESEARCH_SLUGS = collectSlugs(RESEARCH_DIR);

const VALID_EVIDENCE = new Set(['hardware', 'simulation', 'work-recording']);

describe('project content integrity', () => {
  it('verifies every /assets/ reference in projects resolves under public/', () => {
    const assetPattern = /\/assets\/[^\s"')`<>]+/g;
    for (const file of PROJECT_FILES) {
      const content = fs.readFileSync(path.join(PROJECTS_DIR, file), 'utf-8');
      const matches = content.match(assetPattern) ?? [];
      assert.ok(matches.length > 0, `${file} should reference at least one asset`);
      for (const assetPath of matches) {
        const diskPath = path.join(PUBLIC_DIR, assetPath.replace(/^\/+/, ''));
        assert.ok(fs.existsSync(diskPath), `${file}: missing asset ${assetPath}`);
      }
    }
  });

  it('verifies internal /posts/, /projects/, and /research/ links exist in content', () => {
    const linkPattern = /(?:^|["'(\s])\/(posts|projects|research)\/([^\s"')`<>#]+)/g;
    const validResearchSections = new Set(['classics', 'deepdive', 'radar']);
    for (const file of PROJECT_FILES) {
      const content = fs.readFileSync(path.join(PROJECTS_DIR, file), 'utf-8');
      for (const match of content.matchAll(linkPattern)) {
        const kind = match[1];
        const rawSlug = decodeURIComponent(match[2]).replace(/\/+$/, '');
        if (!rawSlug) continue;
        if (kind === 'posts') {
          assert.ok(POST_SLUGS.has(rawSlug), `${file}: broken post link /posts/${rawSlug}/`);
        } else if (kind === 'projects') {
          assert.ok(
            PROJECT_SLUGS.has(rawSlug),
            `${file}: broken project link /projects/${rawSlug}/`,
          );
        } else if (kind === 'research') {
          assert.ok(
            RESEARCH_SLUGS.has(rawSlug) || validResearchSections.has(rawSlug),
            `${file}: broken research link /research/${rawSlug}/`,
          );
        }
      }
    }
  });

  it('enforces evidence classification, 3 homepage featured flagships, and no dead workspace URLs', () => {
    let featuredCount = 0;
    for (const file of PROJECT_FILES) {
      const content = fs.readFileSync(path.join(PROJECTS_DIR, file), 'utf-8');
      assert.equal(
        content.includes('cursor.com/codebase'),
        false,
        `${file}: contains dead cursor.com/codebase link`,
      );

      const fmMatch = content.match(/^---\r?\n([\s\S]*?)\r?\n---/);
      assert.ok(fmMatch, `${file}: missing YAML frontmatter`);
      const frontmatter = fmMatch[1];

      const evidenceMatch = frontmatter.match(/^evidence:\s*["']?([a-z-]+)["']?\s*$/m);
      assert.ok(evidenceMatch, `${file}: missing evidence frontmatter field`);
      assert.ok(
        VALID_EVIDENCE.has(evidenceMatch[1]),
        `${file}: invalid evidence value ${evidenceMatch[1]}`,
      );

      if (/^featured:\s*true\s*$/m.test(frontmatter)) {
        featuredCount++;
      }
    }
    assert.equal(featuredCount, 3, 'Expected exactly 3 featured flagship projects');
  });
});

describe('simulation provenance and artifacts', () => {
  it('matches contact-failure-replay SHA256, stability verdicts, and LF CSV format', () => {
    const metrics = readJson<ContactMetrics>(
      'public/assets/data/contact-failure-replay/metrics.json',
    );
    assert.equal(sha256File(metrics.generator.file), metrics.generator.sha256);
    assert.equal(metrics.methods.baseline.verdict, 'UNSTABLE');
    assert.equal(metrics.methods.energy_tank.verdict, 'STABLE');
    assert.ok(metrics.methods.energy_tank.min_valve_gain < 0.05);
    assert.ok(metrics.methods.energy_tank.valve_throttle_steps > 0);

    const csvBytes = fs.readFileSync(
      path.join(ROOT, 'public/assets/data/contact-failure-replay/trajectory.csv'),
    );
    assert.equal(csvBytes.includes(0x0d), false, 'contact trajectory.csv must use LF');
  });

  it('matches vla-control-bridge SHA256, envelope invariants, and LF CSV format', () => {
    const metrics = readJson<BridgeMetrics>('public/assets/data/vla-control-bridge/metrics.json');
    assert.equal(sha256File(metrics.generator.file), metrics.generator.sha256);
    assert.equal(metrics.methods.guarded.max_envelope_violation_mm, 0);
    assert.ok(metrics.methods.guarded.clamped_or_rejected_chunks > 0);

    const csvBytes = fs.readFileSync(
      path.join(ROOT, 'public/assets/data/vla-control-bridge/trajectory.csv'),
    );
    assert.equal(csvBytes.includes(0x0d), false, 'vla bridge trajectory.csv must use LF');
  });

  it('preserves dual-arm-constraints generator and packager SHA256 provenance', () => {
    const metrics = readJson<GeneratorMetrics>(
      'public/assets/data/dual-arm-constraints/metrics.json',
    );
    assert.equal(sha256File(metrics.generator.file), metrics.generator.sha256);

    const provenance = readJson<DualArmProvenance>(
      'public/assets/data/dual-arm-constraints/r1-provenance.json',
    );
    assert.equal(sha256File('scripts/sync_dual_arm_dynamics.py'), provenance.packager_sha256);
  });
});

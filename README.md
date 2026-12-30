# okou-skills

A collection of reusable [Agent Skills](https://agentskills.io) that are
independent of the VM0 connector catalog.

Skills follow the [Agent Skills specification](https://agentskills.io/specification).

Skills owned by a VM0 connector live with the connector definition in
[okou-connectors](https://github.com/okou-ai/okou-connectors).

## Principles

1. **Single Ownership**: Keep connector-owned skills in `okou-connectors` and independent skills here
2. **Focused Instructions**: Give agents practical guidance for one well-defined capability
3. **Self-Contained**: Keep each skill's instructions and supporting resources together
4. **Security First**: Document commands in `SKILL.md` for security auditing and compliance checks

## Installation

There are multiple ways to install and use these skills:

### 1. Using Claude Code Marketplace

```bash
# Add marketplace
/plugin marketplace add okou-ai/okou-skills

# Install specific skills
/plugin install github-copilot@vm0-skills
/plugin install hackernews@vm0-skills
```

### 2. Direct Download

```bash
# Clone the repository
git clone https://github.com/okou-ai/okou-skills.git

# Copy to personal skills directory
cp -a okou-skills/github-copilot ~/.claude/skills/
cp -a okou-skills/hackernews ~/.claude/skills/

# Or copy to project directory
cp -a okou-skills/github-copilot ./.claude/skills/
cp -a okou-skills/hackernews ./.claude/skills/
```

After installation, restart Claude Code, then ask "What skills are available?" to see installed skills.

## Contributing

To add a new skill or improve an existing one:

1. If the skill belongs to a VM0 connector, contribute it under
   `connectors/<connector-ref>/skill/` in
   [okou-connectors](https://github.com/okou-ai/okou-connectors).
2. For an independent skill, follow the
   [Agent Skills specification](https://agentskills.io/specification).
3. Include a `SKILL.md` file with tested usage examples.
4. Submit a pull request.

## People search

[people-search](people-search/SKILL.md) finds and verifies professional candidates
across public profiles, data tools, organizations, and original work sources.
It covers multi-channel discovery, original-source checking, deduplication,
and task-appropriate expansion and stopping.

```bash
/plugin install people-search@vm0-skills
```

## Slides design

[slides-design](slides-design/SKILL.md) guides the visual design of PowerPoint
and HTML decks, with or without a template. Read the short guide once per deck.
The [full guide](slides-design/references/full.md) offers examples for harder
layout decisions. Both guides are in Chinese.

For example, ask the agent to turn a quarterly report into slides that show
how much of the operating cash flow went to capital spending.

```bash
/plugin install slides-design@vm0-skills
```

## Slides motion

[slides-motion](slides-motion/SKILL.md) adds page transitions and element animations
to existing PPTX or HTML slide decks. Beats follow what each slide says. Scripts
compile native PowerPoint animations or a no-UI HTML motion layer, and then check
that every slide's final state still matches the original.

```bash
/plugin install slides-motion@vm0-skills
```

## Event flyer pack

[event-flyer-pack](event-flyer-pack/SKILL.md) creates coordinated event flyers,
table cards, and Story images with real QR overlays and final-file decoding.
It includes A6 artwork and reduced-size A4 four-up home-print sheets, with
explicit dimensions and print limitations.

```bash
/plugin install event-flyer-pack@vm0-skills
```

## Business document reference index

[business-skill-index](business-skill-index/SKILL.md) provides a
[domain and scenario directory](business-skill-index/references/skill-index.md)
covering 62 skills across 18 scenarios. Agents open one scenario shortlist, then
one skill's metadata file and its pinned source. Supporting templates are read
only when needed. The repository keeps the index and selection prompt, not
copies of the upstream skill collection.

```bash
/plugin install business-skill-index@vm0-skills
```

## Office skills

The [office](office/SKILL.md) entry point bundles the three format-specific
skills below. Runtime discovery loads the top-level package with all its nested
files; the individual directories are not separate default skills.

The following skills are redistributed from
[MiniMax-AI/skills](https://github.com/MiniMax-AI/skills) at commit
[`60aaae52bb2af8162732751a4332f62a5fef518b`](https://github.com/MiniMax-AI/skills/commit/60aaae52bb2af8162732751a4332f62a5fef518b).
Credit for the upstream implementation belongs to MiniMax and its contributors.
Each directory includes its MIT license, original copyright notice, and
`UPSTREAM.md` with the pinned source and distribution history.

| Skill | Capability |
| --- | --- |
| [docx](office/docx/SKILL.md) | Create, edit, and format Word documents with .NET OpenXML. |
| [pdf](office/pdf/SKILL.md) | Create designed PDFs, fill forms, and reformat documents. |
| [xlsx](office/xlsx/SKILL.md) | Read, create, edit, and validate spreadsheets. |

Within each format, `references/common/`, `domains/`, `operations/`, and
`implementation/` separate shared conventions, applicable requirements, task
workflows, and technical details. Start from the relevant `SKILL.md`; all guides
are directly discoverable there. Runtime `scripts/`, `assets/`, and `templates/`
paths remain stable. The PDF package README is an overview, not a second schema
or preset catalog.

The initial import in [PR #407](https://github.com/okou-ai/okou-skills/pull/407)
preserved the upstream files unchanged. This distribution renames the packages
and records local runtime fixes in Git history and each `UPSTREAM.md`.
The platform uses `office` as its default document skill following the production
API rollout of [PR #41735](https://github.com/okou-ai/okou/pull/41735). The legacy
package and its dedicated CI workflow have been retired.

## Resources

- [Agent Skills Specification](https://agentskills.io/specification)

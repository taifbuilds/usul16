import type { Metadata } from "next";

import { CopyButton } from "@/components/ui/CopyButton";
import { getLocale } from "@/lib/i18n/locale";

import { getMcpCopy } from "./copy";
import { MCP_URL, OPENAPI_URL, SNIPPETS, SSE_URL, TOOLS, type ToolName } from "./reference";

export async function generateMetadata(): Promise<Metadata> {
  const t = getMcpCopy(await getLocale());
  return { title: t.metaTitle, description: t.lead, alternates: { canonical: "/mcp" } };
}

/** Text whose `backticked` parts are code. */
function Prose({ text }: { text: string }) {
  return text.split("`").map((part, index) =>
    index % 2 ? (
      <code key={index} dir="ltr" className="rounded-sm bg-surface-2 px-1 py-0.5 font-mono text-[0.875em] text-foreground">
        {part}
      </code>
    ) : (
      part
    ),
  );
}

export default async function McpPage() {
  const locale = await getLocale();
  const t = getMcpCopy(locale);
  const number = new Intl.NumberFormat(locale === "ar" ? "ar-EG" : "en-GB");
  const h2 = "font-serif text-3xl font-semibold";

  return (
    <div className="mx-auto max-w-[90rem] px-4 py-14 sm:px-6 sm:py-18 lg:px-8">
      <header className="grid gap-8 pb-12 lg:grid-cols-[1fr_0.72fr] lg:items-end">
        <div>
          <p className="text-sm font-semibold text-accent">{t.eyebrow}</p>
          <h1 className="mt-4 max-w-4xl font-serif text-5xl font-semibold leading-[1.05] tracking-[-0.025em] sm:text-6xl">{t.title}</h1>
        </div>
        <p className="max-w-xl text-lg leading-8 text-muted">{t.lead}</p>
      </header>

      <section aria-labelledby="endpoints-heading" className="rounded-md border border-border-strong bg-surface">
        <h2 id="endpoints-heading" className="sr-only">{t.endpoints.heading}</h2>
        <div className="p-5 sm:p-7">
          <div className="flex flex-wrap items-baseline justify-between gap-x-8 gap-y-2">
            <p className="font-semibold">{t.endpoints.remote}</p>
            <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm font-semibold text-accent">
              {t.endpoints.facts.map((fact) => <li key={fact}>{fact}</li>)}
            </ul>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <code dir="ltr" className="min-w-0 [overflow-wrap:anywhere] font-mono text-lg text-foreground sm:text-2xl">{MCP_URL}</code>
            <CopyButton primary value={MCP_URL} label={t.endpoints.remote} text={t.copy} />
          </div>
          <p className="mt-1 text-sm text-muted">{t.endpoints.remoteHint}</p>
        </div>
        <div className="grid border-t border-border md:grid-cols-2">
          {[
            { label: t.endpoints.openapi, hint: t.endpoints.openapiHint, url: OPENAPI_URL },
            { label: t.endpoints.sse, hint: t.endpoints.sseHint, url: SSE_URL },
          ].map((row) => (
            <div key={row.url} className="border-border p-5 max-md:[&+&]:border-t sm:px-7 md:[&+&]:border-s">
              <p className="text-sm">
                <span className="font-semibold">{row.label}</span> <span className="text-muted">{row.hint}</span>
              </p>
              <div className="mt-1 flex items-center justify-between gap-3">
                <code dir="ltr" className="min-w-0 [overflow-wrap:anywhere] font-mono text-sm text-foreground/85">{row.url}</code>
                <CopyButton value={row.url} label={row.label} text={t.copy} />
              </div>
            </div>
          ))}
        </div>
      </section>

      <section aria-labelledby="setup" className="py-16">
        <h2 id="setup" className={h2}>{t.sections.setup}</h2>
        <p className="mt-2 max-w-3xl leading-7 text-muted">{t.setupLead}</p>
        <div className="mt-8 grid gap-x-14 gap-y-8 lg:grid-cols-[15rem_minmax(0,1fr)]">
          <nav aria-label={t.onThisPage} className="self-start lg:sticky lg:top-24">
            <p className="text-sm font-semibold">{t.onThisPage}</p>
            <ul className="mt-3 border-y border-border text-sm max-lg:grid max-lg:gap-x-6 max-lg:py-2 sm:max-lg:grid-cols-2 lg:divide-y lg:divide-border">
              {t.guides.map((guide) => (
                <li key={guide.id}>
                  <a href={`#${guide.id}`} className="flex min-h-11 items-center py-2 text-muted transition-colors hover:text-accent">{guide.title}</a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="min-w-0 divide-y divide-border border-t border-border">
            {t.guides.map((guide) => (
              <article key={guide.id} id={guide.id} className="scroll-mt-20 py-9">
                <h3 className="font-serif text-2xl font-semibold">{guide.title}</h3>
                {guide.intro ? <p className="mt-3 max-w-3xl leading-7 text-foreground/85">{guide.intro}</p> : null}
                {guide.steps && guide.steps.length > 1 ? (
                  <ol className="mt-3 max-w-3xl list-decimal space-y-1.5 ps-5 leading-7 text-foreground/85 marker:text-muted">
                    {guide.steps.map((step) => <li key={step}><Prose text={step} /></li>)}
                  </ol>
                ) : guide.steps ? (
                  <p className="mt-3 max-w-3xl leading-7 text-foreground/85"><Prose text={guide.steps[0]} /></p>
                ) : null}
                <div className="mt-5 max-w-3xl space-y-4">
                  {guide.snippets.map(({ name, label }) => (
                    <figure key={name} className="overflow-hidden rounded-md border border-border bg-surface">
                      <figcaption className="flex items-center justify-between gap-4 border-b border-border ps-4 text-sm text-muted">
                        <bdi className="min-w-0 break-words py-2">{label}</bdi>
                        <CopyButton value={SNIPPETS[name]} label={label} text={t.copy} />
                      </figcaption>
                      <pre dir="ltr" tabIndex={0} className="overflow-x-auto p-4 text-left font-mono text-sm leading-6 text-foreground">{SNIPPETS[name]}</pre>
                    </figure>
                  ))}
                </div>
                {guide.note ? <p className="mt-4 max-w-3xl text-sm leading-6 text-muted"><Prose text={guide.note} /></p> : null}
              </article>
            ))}
          </div>
        </div>
      </section>

      <section aria-labelledby="corpus" className="border-t border-border py-16">
        <h2 id="corpus" className={h2}>{t.sections.corpus}</h2>
        <p className="mt-2 max-w-3xl leading-7 text-muted">{t.corpusLead}</p>
        <div className="mt-8 grid gap-x-14 gap-y-12 lg:grid-cols-[1.15fr_0.85fr]">
          <dl className="divide-y divide-border self-start border-y border-border">
            {t.shelf.map((row) => (
              <div key={row.label} className="grid grid-cols-[3.5rem_1fr] items-baseline gap-x-5 py-5">
                <dt className="col-start-2 font-semibold">{row.label}</dt>
                <dd className="col-start-1 row-span-2 row-start-1 font-serif text-3xl font-semibold tabular-nums text-accent">{number.format(row.count)}</dd>
                <dd className="col-start-2 mt-1 text-sm leading-6 text-muted">{row.detail}</dd>
              </div>
            ))}
          </dl>
          <div className="space-y-8">
            {t.corpusFacts.map((fact) => (
              <div key={fact.title}>
                <h3 className="font-serif text-xl font-semibold">{fact.title}</h3>
                <p className="mt-2 leading-7 text-foreground/85">{fact.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section aria-labelledby="tools" className="border-t border-border py-16">
        <h2 id="tools" className={h2}>{t.sections.tools}</h2>
        <p className="mt-2 max-w-3xl leading-7 text-muted">{t.toolsLead}</p>
        <div className="mt-8 overflow-x-auto border-y border-border" tabIndex={0} role="region" aria-labelledby="tools">
          <table className="w-full min-w-[56rem] border-collapse text-sm">
            <thead className="text-muted">
              <tr className="border-b border-border">
                {[t.columns.tool, t.columns.use, t.columns.parameters].map((column) => (
                  <th key={column} scope="col" className="py-4 pe-6 text-start font-semibold">{column}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border align-top">
              {(Object.keys(TOOLS) as ToolName[]).map((name) => (
                <tr key={name}>
                  <th scope="row" className="py-4 pe-6 text-start font-normal"><code dir="ltr" className="font-mono text-foreground">{name}</code></th>
                  <td className="w-[42%] py-4 pe-6 leading-6 text-foreground/85">{t.tools[name]}</td>
                  <td className="w-[34%] py-4 font-mono text-xs leading-6 text-muted">
                    {TOOLS[name].length ? <span dir="ltr" className="inline-block">{TOOLS[name].join(", ")}</span> : <span className="font-sans">{t.noParameters}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="prompts" className="border-t border-border py-16">
        <h2 id="prompts" className={h2}>{t.sections.prompts}</h2>
        <p className="mt-2 max-w-3xl leading-7 text-muted">{t.promptsLead}</p>
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          {t.prompts.map((prompt) => (
            <article key={prompt.title} className="rounded-md border border-border bg-surface">
              <div className="flex items-center justify-between gap-4 border-b border-border py-1 pe-1 ps-5">
                <h3 className="font-semibold">{prompt.title}</h3>
                <CopyButton value={prompt.text} label={prompt.title} text={t.copy} />
              </div>
              <p className="p-5 leading-7 text-foreground/85">{prompt.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section aria-labelledby="limits" className="border-t border-border pt-16">
        <h2 id="limits" className={h2}>{t.sections.limits}</h2>
        <div className="mt-8 grid gap-x-14 gap-y-9 md:grid-cols-2">
          {t.limits.map((limit) => (
            <div key={limit.title}>
              <h3 className="font-serif text-xl font-semibold">{limit.title}</h3>
              <p className="mt-2 max-w-xl leading-7 text-foreground/85"><Prose text={limit.body} /></p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

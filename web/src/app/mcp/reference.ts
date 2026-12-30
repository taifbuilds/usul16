// What the MCP page shows that reads the same in every language: addresses,
// commands, configuration files and the tools' own names. The wording around
// them is in copy.ts.

export const MCP_URL = "https://usul16.com/api/mcp";
export const OPENAPI_URL = "https://usul16.com/api/tools/openapi.json";
export const SSE_URL = "https://usul16.com/api/mcp-sse/sse";

const json = (value: unknown) => JSON.stringify(value, null, 2);

/** Each app spells the same server its own way; a wrong key fails without a clear message. */
export const SNIPPETS = {
  url: MCP_URL,
  openapi: OPENAPI_URL,
  claudeCode: `claude mcp add --transport http usul16 ${MCP_URL}`,
  claudeDesktop: json({ mcpServers: { usul16: { command: "npx", args: ["-y", "mcp-remote", MCP_URL] } } }),
  codex: `codex mcp add usul16 --url ${MCP_URL}`,
  codexConfig: `[mcp_servers.usul16]\nurl = "${MCP_URL}"`,
  gemini: `gemini mcp add --transport http usul16 ${MCP_URL}`,
  geminiConfig: json({ mcpServers: { usul16: { httpUrl: MCP_URL } } }),
  antigravity: json({ mcpServers: { usul16: { serverUrl: MCP_URL } } }),
  cursor: json({ mcpServers: { usul16: { url: MCP_URL } } }),
  vscode: json({ mcpServers: { usul16: { type: "http", url: MCP_URL } } }),
  windsurf: json({ mcpServers: { usul16: { url: MCP_URL, transport: "http" } } }),
  cline: json({ mcpServers: { usul16: { type: "streamableHttp", url: MCP_URL } } }),
  zed: json({ context_servers: { usul16: { url: MCP_URL } } }),
  curl: `# Open one report
curl "https://usul16.com/api/tools/get_report_detail?uid=alkafi-858"

# Search a topic
curl https://usul16.com/api/tools/query_topic_hadiths \\
  -H "Content-Type: application/json" \\
  -d '{"queries": ["البداء"], "max_groups_returned": 5}'`,
  anthropic: `import anthropic

client = anthropic.Anthropic()

with client.beta.messages.stream(
    model="claude-opus-5-6",
    max_tokens=32000,
    betas=["mcp-client-2025-11-20"],
    mcp_servers=[
        {"type": "url", "name": "usul16", "url": "${MCP_URL}"}
    ],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "usul16"}],
    messages=[{
        "role": "user",
        "content": "What do the Four Books report about badāʾ? Cite every report.",
    }],
) as stream:
    message = stream.get_final_message()

print("".join(block.text for block in message.content if block.type == "text"))`,
  openai: `import OpenAI from "openai";

const client = new OpenAI();

const response = await client.responses.create({
  model: "gpt-6.3-astra",
  tools: [
    {
      type: "mcp",
      server_label: "usul16",
      server_url: "${MCP_URL}",
      require_approval: "never",
    },
  ],
  input: "What do the Four Books report about badāʾ? Cite every report.",
});

console.log(response.output_text);`,
} as const;

/** Every tool with its parameters, in the server's order. tests/test_mcp_http_and_rest.py keeps this true. */
export const TOOLS = {
  query_topic_hadiths: ["queries", "chapter_cues", "source_book_ids", "include_collections", "include_supplemental_layers", "verify_orphans", "evaluate_primary_chains", "group_offset", "max_groups_returned"],
  list_corpus_books: ["tier", "query", "split_only", "include_quarantined"],
  get_report_detail: ["uid", "find_parallels"],
  get_hadith_dossier: ["public_id", "include_unmatched_commentaries"],
  compute_witness_ledger: ["witness_ids", "mode", "proposition_queries"],
  run_forensic_sweep: ["queries", "topic_preset", "source_book_ids", "tiers", "include_quarantined", "include_supplemental_layers", "include_full_rijal_matrix"],
  audit_claim_cluster: ["query", "public_ids", "source_book_ids", "limit", "include_uncertain", "include_quarantined"],
  reconstruct_isnad_variants: ["witness_ids", "seed_uid"],
  test_rijal_principle: ["subject", "proposition", "max_examples_per_category"],
  lookup_chain_name: ["name", "limit"],
  get_narrator_dossier: ["person_id", "name", "max_matches", "include_occurrences_limit", "statement_offset", "statement_limit", "verbose"],
  search_reference_texts: ["query", "source_book_ids", "tiers", "sprints", "actions", "include_mujam", "phrase", "limit"],
  search_library: ["query", "limit", "include_quarantined"],
  get_page: ["page", "volume", "source_book_id", "book_id"],
  get_book_metadata: ["source_book_id", "book_id"],
  measure_topic_recall: [],
} as const satisfies Record<string, readonly string[]>;

export type ToolName = keyof typeof TOOLS;
export type SnippetName = keyof typeof SNIPPETS;

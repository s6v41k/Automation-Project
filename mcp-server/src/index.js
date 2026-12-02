import express from "express";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import * as z from "zod/v4";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://api:8000";
const INTERNAL_API_KEY = process.env.INTERNAL_API_KEY;
const PORT = process.env.PORT ?? 3333;

if (!INTERNAL_API_KEY) {
  throw new Error("INTERNAL_API_KEY env var is required");
}

async function callApi(method, path, body) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: { "Content-Type": "application/json", "x-internal-key": INTERNAL_API_KEY },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const detail = data?.detail ? JSON.stringify(data.detail) : text;
    throw new Error(`LoopCasts API ${method} ${path} -> ${res.status}: ${detail}`);
  }
  return data;
}

function textResult(data) {
  return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
}

function errorResult(err) {
  return { content: [{ type: "text", text: `Error: ${err.message}` }], isError: true };
}

// Each MCP request gets a fresh server+transport (stateless mode, no session
// id) — see the SDK's simpleStatelessStreamableHttp example this mirrors.
function buildServer() {
  const server = new McpServer({ name: "loopcasts-ops", version: "1.0.0" });

  server.registerTool(
    "list_expiring_accounts",
    {
      title: "List expiring accounts",
      description:
        "Active LoopCasts accounts whose subscription end_date falls within the next N days (default 30).",
      inputSchema: { within_days: z.number().int().positive().optional() },
    },
    async ({ within_days }) => {
      try {
        const query = within_days ? `?within_days=${within_days}` : "";
        return textResult(await callApi("GET", `/internal/accounts/expiring${query}`));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "list_lapsed_accounts",
    {
      title: "List lapsed accounts",
      description:
        "Active accounts whose subscription ended more than the grace period ago and have not been " +
        "deactivated yet.",
      inputSchema: {},
    },
    async () => {
      try {
        return textResult(await callApi("GET", "/internal/accounts/lapsed"));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "deactivate_account",
    {
      title: "Deactivate account",
      description: "Deactivate a LoopCasts account by id. Confirm with the user before calling this.",
      inputSchema: { account_id: z.number().int().positive() },
    },
    async ({ account_id }) => {
      try {
        return textResult(await callApi("POST", `/internal/accounts/${account_id}/deactivate`));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "reactivate_account",
    {
      title: "Reactivate account",
      description: "Reactivate a previously deactivated LoopCasts account by id.",
      inputSchema: { account_id: z.number().int().positive() },
    },
    async ({ account_id }) => {
      try {
        return textResult(await callApi("POST", `/internal/accounts/${account_id}/reactivate`));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "list_unmatched_payments",
    {
      title: "List unmatched payments",
      description: "Bank transactions that have not been matched to an invoice yet.",
      inputSchema: {},
    },
    async () => {
      try {
        return textResult(await callApi("GET", "/internal/payments/unmatched"));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "get_payment_candidates",
    {
      title: "Get invoice candidates for a payment",
      description:
        "Candidate unpaid invoices for a given bank transaction, by date proximity and amount tolerance.",
      inputSchema: { payment_id: z.number().int().positive() },
    },
    async ({ payment_id }) => {
      try {
        return textResult(await callApi("GET", `/internal/payments/${payment_id}/candidates`));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "match_payment",
    {
      title: "Match payment to invoice",
      description:
        "Mark a bank transaction as matched to a specific invoice. Confirm with the user before calling " +
        "this — it is a real write.",
      inputSchema: { payment_id: z.number().int().positive(), invoice_id: z.number().int().positive() },
    },
    async ({ payment_id, invoice_id }) => {
      try {
        return textResult(
          await callApi("POST", `/internal/payments/${payment_id}/match`, { invoice_id, source: "mcp" })
        );
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  return server;
}

const app = express();
app.use(express.json());

app.post("/mcp", async (req, res) => {
  try {
    const server = buildServer();
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
    await server.connect(transport);
    await transport.handleRequest(req, res, req.body);
    res.on("close", () => {
      transport.close();
      server.close();
    });
  } catch (err) {
    console.error("Error handling MCP request:", err);
    if (!res.headersSent) {
      res.status(500).json({ jsonrpc: "2.0", error: { code: -32603, message: "Internal server error" }, id: null });
    }
  }
});

function methodNotAllowed(_req, res) {
  res
    .writeHead(405)
    .end(JSON.stringify({ jsonrpc: "2.0", error: { code: -32000, message: "Method not allowed." }, id: null }));
}
app.get("/mcp", methodNotAllowed);
app.delete("/mcp", methodNotAllowed);

app.get("/health", (_req, res) => res.json({ status: "ok" }));

app.listen(PORT, () => {
  console.log(`LoopCasts MCP server listening on :${PORT}`);
});

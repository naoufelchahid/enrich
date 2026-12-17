// Serveur Responses local. Jamais de redirection vers un service distant.
import http from "node:http";
import fs from "node:fs";
import zlib from "node:zlib";
let turns = 0;
http
  .createServer(async (req, res) => {
    if (req.method !== "POST" || !req.url.endsWith("/responses")) {
      res.writeHead(404).end();
      return;
    }
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const bytes = Buffer.concat(chunks);
    const data = JSON.parse(
      req.headers["content-encoding"] === "zstd"
        ? zlib.zstdDecompressSync(bytes)
        : bytes,
    );
    const tools = (data.tools ?? []).map((t) => t.name ?? t.type);
    fs.appendFileSync(
      "/out/tours.jsonl",
      JSON.stringify({
        session: req.headers.session_id ?? data.prompt_cache_key,
        turn: ++turns,
        tools,
        format: data.text?.format,
      }) + "\n",
    );
    const collecte = fs.existsSync("/graphe");
    const role = JSON.stringify(data.input).match(
      /ROLE_(identification|persona|recherche|angle|writer|reviewer|operation_sender|sender)/,
    )?.[1];
    if (tools.some((t) => t !== "message_user") || turns > (fs.existsSync("/catalogue.json") ? 44 : collecte ? 22 : 3)) {
      res.writeHead(403).end();
      return;
    }
    res.writeHead(200, { "Content-Type": "text/event-stream" });
    if (collecte && !role) {
      res.writeHead(400).end();
      return;
    }
    const reply = collecte
      ? JSON.stringify({
          response: {
            valeur: fs.readFileSync("/out/" + role + ".json", "utf8"),
          },
        })
      : turns < 3
        ? "{}"
        : JSON.stringify({ response: null });
    const item = {
      type: "message",
      id: "msg_1",
      role: "assistant",
      status: "completed",
      content: [{ type: "output_text", text: reply, annotations: [] }],
    };
    const event = (type, fields) =>
      res.write(
        "event: " +
          type +
          "\ndata: " +
          JSON.stringify({ type, ...fields }) +
          "\n\n",
      );
    event("response.created", {
      response: { id: "resp_1", status: "in_progress" },
    });
    event("response.output_item.added", {
      output_index: 0,
      item: { ...item, status: "in_progress", content: [] },
    });
    event("response.output_text.delta", {
      output_index: 0,
      content_index: 0,
      item_id: item.id,
      delta: reply,
    });
    event("response.output_item.done", { output_index: 0, item });
    event("response.completed", {
      response: {
        id: "resp_1",
        status: "completed",
        output: [item],
        usage: { input_tokens: 1, output_tokens: 1, total_tokens: 2 },
      },
    });
    res.end();
  })
  .listen(8765, "127.0.0.1", () => fs.writeFileSync("/tmp/ready", "1"));

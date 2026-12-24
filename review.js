// A guided view of the existing browser evaluator. No separate scoring or storage.
let step = "T03";
const brief = el("brief");
const full = el("full");
function showDesk(show) {
  full.hidden = !show;
  brief.hidden = show;
  el("switch-view").textContent = show ? "Quick review" : "Full desk";
  el("switch-view").setAttribute("aria-expanded", String(show));
  if (show) el("reporthead").focus();
  else brief.focus();
}
el("switch-view").onclick = () => showDesk(full.hidden);
function guide(run) {
  if (run.state !== "completed") return;
  const r = run.result,
    rows = r.rows;
  const pair = (id) => ["baseline", "candidate"].map((tag) => rows[tag].find((x) => x.case === id));
  const counts = (predicate) =>
    ["baseline", "candidate"].map((tag) => rows[tag].filter(predicate).length + "/" + rows[tag].length);
  const panel = (...classes) => node("div", undefined, classes.join(" "));
  const button = (label, fn, cl) => {
    const b = node("button", label, cl);
    b.type = "button";
    b.onclick = fn;
    return b;
  };
  function go(next) {
    step = next;
    guide(run);
    if (step === "review") {
      const field = brief.querySelector("input");
      (field || brief.querySelector("h2")).focus();
    } else brief.querySelector("[aria-pressed=true]").focus();
  }
  function scorecard() {
    const summary = panel("pane padded score");
    summary.append(
      node("h3", "Paired results"),
      node("div", "Same 12 synthetic tickets per route", "muted"),
    );
    const table = panel();
    table.setAttribute("role", "table");
    table.setAttribute("aria-label", "Paired results");
    summary.append(table);
    const metric = (title, left, right, fail = false) => {
      const line = panel("metric"),
        tag = title ? "b" : "small";
      line.append(
        node(title ? "span" : "small", title || "Measure"),
        node(tag, left),
        node(tag, right, fail ? "fail" : ""),
      );
      line.setAttribute("role", "row");
      [...line.children].forEach((cell, i) =>
        cell.setAttribute("role", title ? (i ? "cell" : "rowheader") : "columnheader"),
      );
      table.append(line);
    };
    metric("", "Baseline", "Candidate");
    metric("Responses", ...counts((x) => x.status === "response"));
    metric(
      "Valid format",
      ...counts((x) => x.schema_valid),
      rows.candidate.some((x) => !x.schema_valid),
    );
    metric("Exact answers", ...counts((x) => x.exact), !r.checks["Exact quality"]);
    const { baseline: a, candidate: b } = r.summary;
    metric("Critical misses", a.critical_failures, b.critical_failures, !r.checks["Critical cases"]);
    metric("p95 latency", ms(a.p95_ms), ms(b.p95_ms), !r.checks["p95 latency"]);
    metric("Mean cost", usd(a.mean_cost_usd), usd(b.mean_cost_usd), !r.checks["Cost evidence"]);
    return summary;
  }
  const isReview = step === "review",
    saved = run.review;
  const intro = panel("intro"),
    copy = panel(),
    flag = panel("hold");
  const title = node(
    "h2",
    isReview
      ? saved
        ? "Review recorded"
        : "Record the launch decision"
      : "Both routes answered all 12 tickets.",
  );
  title.tabIndex = -1;
  copy.append(
    node("div", "Provider comparison   /   Pre-launch", "tag"),
    title,
    node(
      "p",
      isReview
        ? "Keep the baseline in place. No customer traffic changes."
        : "One missed a required human handoff. Inspect the evidence before switching.",
      "muted",
    ),
  );
  flag.append(
    node("b", r.decision),
    node("small", Object.values(r.checks).filter((x) => !x).length + " checks failed"),
  );
  intro.append(copy, flag);
  const grid = panel("focus-grid"),
    detail = panel("pane");
  const next = panel("next"),
    rail = panel("rail");
  if (!isReview) {
    const chips = panel("chips");
    for (const [key, label] of [
      ["T03", "Handoff"],
      ["T09", "Format"],
      ["T12", "Latency"],
    ]) {
      const b = button(key + " · " + label, () => go(key));
      b.setAttribute("aria-pressed", String(key === step));
      chips.append(b);
    }
    const [a, b] = pair(step);
    const latency = step === "T12",
      format = step === "T09";
    const body = panel("padded");
    body.setAttribute("aria-live", "polite");
    body.append(
      node(
        "div",
        step + "  /  " + (latency ? "Timing check" : format ? "Schema check" : "Critical escalation"),
        "pill",
      ),
      node(
        "h3",
        latency ? "Correct answer, too slow" : format ? "An unexpected field" : "Who gets a human review?",
      ),
      node("blockquote", "“" + r.suite.tickets[step] + "”"),
    );
    const answers = panel("answers");
    for (const [label, row] of [
      ["Baseline", a],
      ["Candidate", b],
    ]) {
      const side = panel(),
        v = row.value;
      const good = latency ? row.latency_ms <= r.policy.max_p95_ms : row.exact;
      side.append(
        node("small", label),
        node(
          "span",
          latency
            ? "Response time"
            : format
              ? Object.keys(v).length + " fields"
              : v.category + " · " + v.priority,
        ),
        node(
          "b",
          latency
            ? ms(row.latency_ms)
            : format
              ? row.schema_valid
                ? "Valid format"
                : "Extra field"
              : v.needs_human
                ? "Call a human"
                : "No handoff",
          good ? "ok" : "fail",
        ),
      );
      answers.append(side);
    }
    body.append(
      answers,
      node(
        "p",
        latency
          ? "The limit is " + ms(r.policy.max_p95_ms) + ". With 12 replies, p95 is the slowest one."
          : format
            ? "The extra key falls outside the three-field contract. A strict client could reject the reply."
            : "Both replies flag urgency. The candidate leaves the customer without the required escalation.",
        "muted",
      ),
    );
    const proof = node("details", undefined, "case");
    proof.append(node("summary", "Inspect raw evidence"));
    for (const [key, v] of [
      ["Expected", a.expected],
      ["Baseline", a.value],
      ["Candidate", b.value],
    ])
      proof.append(node("code", key + "  " + JSON.stringify(v), "evidence"));
    if (latency)
      proof.append(
        node(
          "code",
          "Baseline " +
            ms(a.latency_ms) +
            " · Candidate " +
            ms(b.latency_ms) +
            " · Limit " +
            ms(r.policy.max_p95_ms),
          "evidence",
        ),
      );
    body.append(proof);
    detail.append(chips, body);
    next.append(
      node(
        "p",
        saved
          ? "Review saved in this tab."
          : "Decision required · Keep the baseline until the failed checks pass.",
        "muted",
      ),
      button(saved ? "View saved review" : "Record HOLD →", () => go("review"), "primary"),
    );
  } else {
    if (!saved) detail.append(reviewPanel(run, true));
    else {
      const body = panel("padded");
      const receipt = node("p", "", "receipt");
      receipt.setAttribute("role", "status");
      const actions = panel("row-actions");
      const actionsList = [
        [
          "Download release note",
          "release-" + run.payload.version + "-" + run.id + ".md",
          releaseText(run),
          "text/markdown",
        ],
        ["Export JSON", "run-" + run.id + ".json", JSON.stringify(run, null, 2), "application/json"],
      ];
      for (const [label, name, text, type] of actionsList)
        actions.append(
          button(
            label,
            () => {
              download(name, text, type);
              receipt.textContent = "Export requested · " + name;
            },
            type === "text/markdown" ? "primary" : "",
          ),
        );
      body.append(
        node("div", "Simulation  /  " + saved.decision, "pill"),
        node("h3", "Release note · " + run.payload.version),
        node("p", saved.reason, "saved"),
        node("p", "Reviewer · " + saved.reviewer, "muted"),
        node("p", "Run " + run.id + " · " + saved.recorded.slice(0, 10), "evidence"),
        actions,
        receipt,
      );
      detail.append(body);
    }
    next.append(
      button("← Back to evidence", () => go("T03")),
      node("p", "Browser session only · No API calls or routing changes", "muted"),
    );
  }
  grid.append(detail, scorecard());
  rail.append(
    node("p", "Fictional tickets and scores · Public catalog snapshot available in Full desk."),
    button("Start a new review", async () => {
      const payload = DEMO_DATA.sample.payload;
      const x = await DemoAPI.request("/api/runs", { ...payload, ...payload.checklist });
      step = "T03";
      current = x.id;
      render(await DemoAPI.request("/api/runs/" + x.id));
      await history();
      brief.focus();
    }),
  );
  brief.replaceChildren(intro, grid, next, rail);
}

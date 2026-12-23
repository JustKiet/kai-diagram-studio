"""Pattern gallery — one runnable example per diagram type. Copy the closest one and adapt it.

    python gallery.py                   # renders everything to ./gallery_out and prints lint results
    python gallery.py flow erd          # render selected examples
    python gallery.py --theme classic   # the previous indigo look (icons, rounded cards)
"""
import argparse
import os
from functools import partial
from html import escape
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from diagram import *
import c4_gallery

OUT = "gallery_out"
FORMATS = ("png", "svg", "drawio", "pdf")
render = partial(render, formats=FORMATS)
mermaid = partial(mermaid, formats=FORMATS)


def layered():
    """Layered architecture across trust zones (the 'hero' diagram), laid out edge-first with board().

    Rows are shared across zones, so every crossing runs straight: LB, API and Order service sit in one row,
    and the cloud providers sit directly above the box that calls them. Row 2 is left empty on purpose: it is
    the gutter where the egress verbs go."""
    body = board(
        at(1, 1, comp("u", "user", "Shopper", "Web and mobile", cls="actor")),
        at(2, 1, comp("waf", "shield-check", "WAF + CDN", "TLS, rate limits")),
        at(3, 1, comp("lb", "network", "Load balancer", "Health-checked")),
        at(3, 2, comp("api", "server", "Storefront API", "Catalogue, cart, checkout")),
        at(3, 3, comp("ord", "workflow", "Order service", "Orders, payments, receipts", cls="key"), span=2),
        at(4, 2, comp("rd", "gauge", "Redis", "Sessions, cart", shape="cache")),
        at(4, 3, comp("pg", "database", "PostgreSQL", "Orders, customers", shape="database")),
        at(1, 3, comp("pay", "credit-card", "Payment gateway", "Card processing")),
        at(1, 4, comp("mail", "mail", "Email service", "Receipts")),
        cols=[200, 210, 190, 190],
        regions=[
            region("z_net", "Internet", cols=1, rows=1, tone="outside"),
            region("z_dmz", "DMZ", cols=1, rows=(2, 3), tone="deep"),
            region("z_priv", "Private network", cols=(2, 4), rows=(3, 4), sub="no inbound from the internet"),
            region("g_app", "Application tier", cols=(2, 4), rows=3, kind="group"),
            region("g_data", "Data tier", cols=(2, 4), rows=4, kind="group"),
            region("z_cloud", "Cloud provider", cols=(3, 4), rows=1, tone="white"),
        ],
        gutters={1: 96, 2: 60}, row_gutters={2: 16}, row_gap=18, col_gap=24,
    )
    e = [edge("u", "waf", l="HTTPS"), edge("waf", "lb", l="filtered"),
         edge("lb", "api", fs="right", ts="left", l="routes"),
         edge("api", "ord", fs="right", ts="left", l="submits"),
         edge("api", "rd", t="data", l="caches"),
         edge("ord", "pg", t="data", l="writes"),
         edge("ord", "pay", fs="top", ts="bottom", t="egress", l="charges"),
         edge("ord", "mail", fs="top", ts="bottom", t="egress", l="sends receipts")]
    return render("layered_architecture", "Only the order service leaves the private network",
                  "Shoppers enter through the DMZ; card charges and receipts are the only egress",
                  body, e, legend=["rg-outside", "rg-deep", "rg-zone", "rg-white", "sync", "data", "egress"],
                  legend_labels={"rg-outside": "Internet", "rg-deep": "DMZ", "rg-zone": "Private network",
                                 "rg-white": "Cloud provider", "egress": "Leaves the private network"},
                  width=1200, out_dir=OUT, target="docx-landscape")


def flow():
    """Decision flowchart on an explicit grid: main path in the centre column, branches left/right."""
    W = "width:280px"
    g = grid(
        cell(1, 2, comp("s1", "shopping-cart", "Checkout submitted", "", cls="key", style=W)),
        cell(2, 2, comp("d1", "circle-help", "Stock available?", "", cls="dec", style="width:220px")),
        cell(2, 3, comp("oos", "circle-x", "Show out-of-stock", "Suggest alternatives", cls="warn", style="width:230px")),
        cell(3, 2, comp("s2", "credit-card", "Authorise payment", "Via gateway", style=W)),
        cell(4, 2, comp("d2", "circle-help", "Approved?", "", cls="dec", style="width:220px")),
        cell(4, 1, comp("fail", "circle-x", "Payment failed", "Let the shopper retry", cls="warn", style="width:230px")),
        cell(5, 2, comp("ok", "circle-check", "Order confirmed", "Email receipt", cls="primary", style=W)),
        template="1fr 1.2fr 1fr", row_gap=34)
    e = [edge("s1", "d1"), edge("d1", "oos", fs="right", ts="left", l="No"), edge("d1", "s2", l="Yes"),
         edge("s2", "d2"), edge("d2", "fail", fs="left", ts="right", l="No"), edge("d2", "ok", l="Yes")]
    return render("decision_flow", "Checkout Flow", "Decisions branch; failure paths go sideways", g, e,
                  width=1000, out_dir=OUT, target="docx-portrait")


def states():
    """State machine: terminal states grey, the 'live' state emphasised, every transition labelled."""
    S = "width:210px"
    g = grid(
        cell(1, 2, comp("pend", "clock-4", "Pending", "Awaiting payment", style=S)),
        cell(2, 1, comp("new", "shopping-cart", "Created", "", cls="key", style="width:180px")),
        cell(2, 3, comp("paid", "circle-check", "Paid", "Ready to ship", cls="primary", style=S)),
        cell(3, 2, comp("canc", "circle-x", "Cancelled", "", cls="term", style=S)),
        cell(2, 4, comp("ship", "truck", "Shipped", "", cls="term", style=S)),
        cols=4, row_gap=60, col_gap=64)
    e = [edge("new", "pend", fs="top", ts="left", l="Submit", lt=0.3),
         edge("pend", "paid", fs="right", ts="top", l="Payment OK", lt=0.3),
         edge("pend", "canc", l="Timeout"),
         edge("paid", "canc", fs="bottom", ts="right", l="Refund", lt=0.3),
         edge("paid", "ship", fs="right", ts="left", l="Dispatch", ly=-14)]
    return render("state_machine", "Order Lifecycle", "Only Paid orders can ship", g, e, width=1000, out_dir=OUT, target="docx-portrait")


def erd():
    """ERD as entity cards on a 4-column grid; cardinality on the connectors."""
    g = grid(
        cell(1, 1, entity("cu", "CUSTOMER", "", [("id", "uuid", "PK"), ("email", "text"), ("created_at", "timestamp")]), valign="start"),
        cell(1, 2, entity("or", "ORDER", "One checkout", [("id", "uuid", "PK"), ("customer_id", "uuid", "FK"), ("status", "text", "", True), ("total", "numeric")]), valign="start"),
        cell(1, 3, entity("li", "ORDER_LINE", "", [("order_id", "uuid", "FK"), ("product_id", "uuid", "FK"), ("qty", "int")]), valign="start"),
        cell(1, 4, entity("pr", "PRODUCT", "", [("id", "uuid", "PK"), ("sku", "text"), ("price", "numeric")]), valign="start"),
        cell(2, 2, entity("pa", "PAYMENT", "Gateway reference", [("id", "uuid", "PK"), ("order_id", "uuid", "FK"), ("gateway_ref", "text")]), valign="start"),
        cols=4, row_gap=56, col_gap=58, style="padding-bottom:10px")
    e = [edge("cu", "or", fs="right", ts="left", l="1 : n"), edge("or", "li", fs="right", ts="left", l="1 : n"),
         edge("pr", "li", fs="left", ts="right", l="1 : n"), edge("or", "pa", l="1 : n  settles")]
    return render("erd", "Data Model", "Highlighted field drives the order lifecycle", g, e, width=1150, out_dir=OUT, target="docx-landscape")


def layers():
    html, e = ladder([
        ("l1", "Edge protection", "WAF rules, rate limits, bot challenge", "DMZ", "neutral", "Request rejected", "muted", False),
        ("l2", "Authentication", "Session or token validated", "App", "primary", "Sign-in required", "warn", False),
        ("l3", "Authorisation", "Role and ownership checks", "App", "primary", "403 Forbidden", "warn", True),
        ("l4", "Input validation", "Schema and size limits", "App", "primary", "400 Bad request", "warn", False),
    ], final=("done", "Request processed", "Every layer passed"))
    return render("layer_ladder", "Request Defence Layers", "What each layer checks and what happens if it fails",
                  html, e, width=1000, out_dir=OUT, target="docx-portrait")


def security():
    html = bands([
        ("b1", "network", "Network", "Segmentation", [("Private subnets", "Databases unreachable from the internet"), ("WAF", "OWASP rule set"), ("Egress allowlist", "Only approved endpoints"), ("TLS 1.2+", "Everywhere")]),
        ("b2", "key-round", "Identity", "People and services", [("SSO + MFA", "Staff access"), ("RBAC", "Least privilege"), ("Service roles", "Per environment"), ("Secrets vault", "No secrets in code")]),
        ("b3", "database", "Data", "At rest and in transit", [("Encryption at rest", "Volume and backup"), ("Minimised PII", "Only what is needed"), ("Backups", "Tested restore"), ("Retention", "Per policy")]),
    ])
    return render("security_bands", "Security Architecture", "Defence in depth", html, [], width=1150, out_dir=OUT, target="docx-landscape")


def roadmap():
    html = timeline(12, [
        ("Phases", "Gated", [(1, 2, "Discovery", "phase"), (3, 8, "Build", "phase"), (9, 10, "Test", "phase"), (11, 12, "Launch", "phase")]),
        ("Sprints", "Two weeks", [(3, 4, "S1", "sprint"), (5, 6, "S2", "sprint"), (7, 8, "S3", "sprint")]),
        ("---", "Workstreams", []),
        ("Backend", "40 MD", [(3, 8, "W3–W8", "lane")]),
        ("Frontend", "30 MD", [(4, 9, "W4–W9", "lane")]),
        ("Project management", "", [(1, 12, "W1–W12", "muted")]),
    ], milestones=[(2, "Gate 0"), (8, "Gate 1"), (10, "Gate 2"), (11, "Go-live")])
    return render("timeline", "Delivery Timeline", "Phases, sprints, gates and workstreams", html, [], width=1150, out_dir=OUT, target="docx-landscape")


def components():
    body = row(
        svc("s_api", "server", "Storefront API", [chip("Catalogue", "Search, filters"), chip("Cart", "Redis-backed"), chip("Checkout", "Validates, submits")], style="flex:1"),
        svc("s_ord", "workflow", "Order service", [chip("Order manager", "State machine"), chip("Payment adapter", "Gateway client"), chip("Notifier", "Receipts")], cls="key", style="flex:1"),
        gap=120)
    e = [edge("s_api", "s_ord", fs="right", ts="left", l="submits order")]
    return render("component_view", "Component View", "Modules inside each service", body, e, legend=["sync"], width=1000, out_dir=OUT, target="docx-portrait")


def deployment():
    body = row(
        subnet("sn_app", "App subnet", node("a1", "server", "App VM x2", ["4 vCPU", "8 GB"], "API and order service containers"), style="flex:1"),
        subnet("sn_db", "Data subnet", node("d1", "database", "DB VM", ["8 vCPU", "32 GB", "RAID 10"], "PostgreSQL primary + replica", cls="key"), sub="(app subnet only)", style="flex:1"),
        gap=90)
    e = [edge("sn_app", "sn_db", fs="right", ts="left", t="data", l="5432")]
    return render("deployment", "Deployment Topology", "Node cards with spec pills", body, e, legend=["data"], width=1000, out_dir=OUT, target="docx-portrait")


def sequence():
    code = """sequenceDiagram
autonumber
participant B as Browser
participant A as Storefront API
participant O as Order service
participant G as Payment gateway
B->>A: POST /checkout
A->>O: Create order
O->>G: Authorise card
G-->>O: Approved
O-->>A: Order confirmed
A-->>B: 201 Created + receipt
"""
    return mermaid("sequence", code, "Checkout Sequence", "Mermaid, framed to match the rest of the set", width=1000, out_dir=OUT, target="docx-portrait")


def data_flow():
    intake = comp("request", "mouse-pointer-click", "Dispatcher", "External actor", cls="actor")
    validation = comp("validate", "list-checks", "Validate booking", "Process", cls="key")
    records = comp("records", "database", "Shipment records", "Data store")
    errors = comp("errors", "inbox", "Rejected bookings", "Data store")
    body = grid(cell(1, 1, intake), cell(1, 2, validation), cell(1, 3, records),
                cell(2, 2, errors), col_gap=130, row_gap=62)
    edges = [edge("request", "validate", fs="right", ts="left", l="Pickup details"),
             edge("validate", "records", fs="right", ts="left", l="Validated record"),
             edge("validate", "errors", t="warn", l="Rejected request")]
    return render("data_flow", "Data Flow · Pickup Intake", "Labels identify the data moving between actors, processes and stores.",
                  body, edges, legend=["sync", "warn"], legend_labels={"sync": "Validated data path", "warn": "Rejected data path"},
                  out_dir=OUT, target="docx-portrait")


def residency():
    private = zone("eu", "European Union · Restricted data", row(
        comp("raw", "database", "Booking store", "Customer details stay in the region"),
        comp("filter", "shield-check", "Aggregate metrics", "Removes identifiers", cls="key"), gap=80), ic="lock")
    shared = zone("global", "Global · Anonymous analytics",
                  comp("analytics", "chart-no-axes-combined", "Reporting", "Uses anonymous pickup totals"),
                  cls="z-cloud", ic="cloud")
    body = row(private, shared, gap=132, style="justify-content:center")
    edges = [edge("raw", "filter", fs="right", ts="left", l="Raw records"),
             edge("filter", "analytics", fs="right", ts="left", t="egress", l="Anonymous totals")]
    return render("data_residency", "Data Residency · Pickup Reporting", "Only anonymous counts leave the regional boundary.",
                  body, edges, legend=["z-private", "z-cloud", "egress"], out_dir=OUT, target="docx-portrait")


def pipeline():
    stages = [comp("event", "inbox", "Ingest events", "Pickup status changes"),
              comp("queue", "aws-sqs", "Amazon Simple Queue Service", "Buffers events"),
              comp("clean", "filter", "Normalize", "Validates event shape"),
              comp("report", "chart-no-axes-combined", "Publish metrics", "Refreshes reporting", cls="primary")]
    body = grid(*(cell(1, i, stage) for i, stage in enumerate(stages, 1)), cols=4, col_gap=43)
    edges = [edge(source, target, fs="right", ts="left", t="async")
             for source, target in zip(("event", "queue", "clean"), ("queue", "clean", "report"))]
    return render("event_pipeline", "Event Pipeline · Pickup Status", "A queue decouples event intake from processing.",
                  body, edges, legend=["async"], out_dir=OUT, target="docx-landscape", width=1150)


def node_shapes():
    examples = (
        ("service", "server", "Service", "Processes requests", "card"),
        ("database", "database", "Relational database", "Stores shipment records", "database"),
        ("objects", "archive", "Object storage", "Keeps uploaded files", "object-storage"),
        ("queue", "list-ordered", "Message queue", "Holds jobs for workers", "queue"),
        ("stream", "waves", "Event stream", "Retains ordered events", "stream"),
        ("cache", "zap", "Cache", "Serves short-lived values", "cache"),
        ("file", "file-text", "Document", "Represents one file", "document"),
        ("review", None, "Valid booking?", "Branches by outcome", "decision"),
        ("end", None, "Booking closed", "Ends the activity", "terminal"),
    )
    body = grid(*(cell(index // 3 + 1, index % 3 + 1,
                       comp(cid, ic, label, desc, shape=shape, style="width:100%"))
                  for index, (cid, ic, label, desc, shape) in enumerate(examples)), cols=3, col_gap=25, row_gap=20)
    return render("node_shapes", "Diagram Studio · Node shapes", "Use outlines and written labels to show each element’s role.",
                  body, out_dir=OUT, target="docx-portrait")


GROUPS = {
    "C4": (
        ("c4_context", "System context", "One software system, its users and direct dependencies.", c4_gallery.context),
        ("c4_containers", "Container diagram", "The applications and data store inside Parcel Desk.", c4_gallery.containers),
        ("c4_components", "Component diagram", "Responsibilities inside the Dispatch API container.", c4_gallery.components),
        ("c4_code", "Code diagram", "Selected classes and interfaces inside Booking Service.", c4_gallery.code),
        ("c4_landscape", "System landscape", "The systems and people across Fulfilment Operations.", c4_gallery.landscape),
        ("c4_dynamic", "Dynamic · Collaboration", "Numbered interactions for one pickup booking.", c4_gallery.dynamic),
        ("c4_dynamic_sequence", "Dynamic · Sequence", "The same booking scenario on participant lifelines.", c4_gallery.dynamic_sequence),
        ("c4_deployment", "Deployment diagram", "Container instances and Amazon Web Services infrastructure in production.", c4_gallery.deployment),
    ),
    "System design": (
        ("node_shapes", "Node shapes", "A visual key for resources, decisions and terminal states.", node_shapes),
        ("layered", "Architecture and trust zones", "Public, private and provider boundaries.", layered),
        ("components", "Service modules", "Modules grouped by service and request path.", components),
        ("deployment", "Infrastructure and network topology", "Subnets, hosts and their runtime specifications.", deployment),
        ("security", "Defence in depth", "Controls grouped by protection layer.", security),
        ("layers", "Layered checks", "Request validation and failure outcomes.", layers),
    ),
    "Process and data": (
        ("flow", "Decision flowchart", "A decision path and its failure branches.", flow),
        ("states", "State machine", "An order lifecycle and its transitions.", states),
        ("erd", "Entity relationship diagram", "Relational entities and cardinalities.", erd),
        ("sequence", "Sequence diagram", "Request and response messages in a checkout.", sequence),
        ("roadmap", "Delivery timeline", "Delivery windows, tracks and milestones.", roadmap),
        ("data_flow", "Data flow", "Actors, processes, stores and the data moving between them.", data_flow),
        ("residency", "Data residency", "Sensitive and anonymous data across regional boundaries.", residency),
        ("pipeline", "Event pipeline", "A queue and its downstream transformation stages.", pipeline),
    ),
}
ALL = {name: run for entries in GROUPS.values() for name, _, _, run in entries}


def write_index(out, entries):
    cards = []
    for group, title, details, result in entries:
        png = Path(result["png"]).name
        extra = "".join(f'<a href="{escape(Path(result[k]).name)}" download>{label}</a>'
                        for k, label in (("pdf", "PDF"), ("svg", "SVG"), ("drawio", "draw.io")) if result.get(k))
        cards.append(f'''<article class="card" data-group="{escape(group)}">
  <a class="preview" href="{escape(png)}" data-title="{escape(title)}" aria-label="Enlarge {escape(title)}">
    <img src="{escape(png)}" alt="{escape(title)} example" loading="lazy">
  </a>
  <div class="details"><p class="category">{escape(group)}</p><h2>{escape(title)}</h2><p>{escape(details)}</p>
    <nav aria-label="{escape(title)} downloads"><a href="{escape(png)}" download>PNG</a>{extra}</nav>
  </div>
</article>''')
    template = Path(__file__).with_name("gallery_template.html").read_text(encoding="utf-8")
    cloud_marks = "\n".join(f'<li>{icon(key, 24)}<span>{escape(label)}<code>{escape(key)}</code></span></li>'
                            for key, label in BRAND_ICONS.items())
    font = Path(os.path.relpath(ASSETS / "fonts" / "HankenGrotesk.ttf", out)).as_posix()
    face = f'@font-face {{ font-family: "Hanken Grotesk"; src: url("{font}") format("truetype"); font-weight: 100 900; }}'
    page = (template.replace("<!-- diagrams -->", "\n".join(cards)).replace("<!-- cloud marks -->", cloud_marks)
            .replace("/* font-face */", face))
    (out / "index.html").write_text(page, encoding="utf-8")


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("diagrams", nargs="*", metavar="DIAGRAM")
    parser.add_argument("--out", default=OUT, type=Path, help="directory for the gallery and exports")
    parser.add_argument("--list", action="store_true", help="list example keys")
    parser.add_argument("--strict", action="store_true", help="fail if a render reports lint warnings")
    parser.add_argument("--theme", default="plan", choices=sorted(THEMES), help="visual theme (default: plan)")
    args = parser.parse_args()
    set_theme(args.theme)
    if args.list:
        print(*ALL, sep="\n")
        return 0
    unknown = set(args.diagrams) - ALL.keys()
    if unknown:
        parser.error(f"unknown examples: {', '.join(sorted(unknown))}; use --list to see the keys")
    OUT = args.out.resolve()
    entries = []
    for group, examples in GROUPS.items():
        for name, title, details, run in examples:
            if args.diagrams and name not in args.diagrams:
                continue
            options = dict(out_dir=OUT, formats=FORMATS, target="docx-landscape") if group == "C4" else {}
            try:
                entries.append((group, title, details, run(**options)))
            except FileNotFoundError as exc:  # Mermaid examples need the Mermaid CLI
                if "mmdc" not in str(exc):
                    raise
                print(f"[gallery] skipped {name}: Mermaid CLI (mmdc) is not installed "
                      "(npm install -g @mermaid-js/mermaid-cli); keeping any previous render")
                kept = {k: OUT / f"{name}.{k}" for k in ("png", "pdf", "svg", "drawio")}
                if kept["png"].exists():
                    entries.append((group, title, details,
                                    {"warnings": [], **{k: str(v) for k, v in kept.items() if v.exists()}}))
    write_index(OUT, entries)
    total = sum(len(result["warnings"]) for _, _, _, result in entries)
    print(f"\n{len(entries)} diagrams, {total} lint warnings. Gallery: {OUT / 'index.html'}")
    return int(args.strict and total > 0)


if __name__ == "__main__":
    raise SystemExit(main())

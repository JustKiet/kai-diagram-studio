"""Benchmark: the hand-drawn 'Sandboxed agent anatomy' figure, rebuilt with diagram-studio's board()."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from diagram import *  # noqa: E402,F403

OUT = str(Path(__file__).resolve().parent / "after")


def anatomy():
    f = "flex:1"
    gw = row(comp("policy", "", "Policy", "rules you own", style=f), comp("appr", "", "Approvals", "you decide", style=f),
             comp("logs", "", "Logs", "audit trail", style=f), comp("prov", "", "Providers", "hold the keys", style=f),
             gap=12, style="width:100%")
    body = board(
        at(1, 2, gw, span=3),
        at(2, 1, comp("recv", "", "agento11y receiver", "local viewer or Grafana")),
        at(3, 1, comp("repo", "", "Repo on host", "main and your branches")),
        at(4, 1, comp("ide", "", "You and your IDE", "VS Code, Cursor, terminal")),
        at(2, 2, comp("hooks", "", "agento11y hooks", "guards, traces")),
        at(2, 3, comp("codex", "", "Codex", "agent loop")),
        at(3, 2, comp("ws", "", "Workspace copy", "kept on stop, gone on delete"), span=2),
        at(4, 2, comp("tool", "", "Toolchain and shell", "compilers, tests, linters"), span=2),
        at(2, 4, comp("proxy", "", "Egress proxy", "allow list, per binary", style="height:100%"), rspan=4, valign="stretch"),
        at(2, 5, comp("api", "", "Model API", "OpenAI endpoint")),
        at(3, 5, comp("reg", "", "Package registries", "npm, PyPI, crates")),
        at(4, 5, comp("git", "", "Git host", "GitHub, Azure DevOps")),
        at(5, 5, comp("else", "", "Everything else", "no rule, no route", cls="ghost")),
        cols=[196, 142, 142, 150, 160],
        regions=[
            region("gw", "OpenShell gateway", cols=(2, 4), rows=1, kind="band", sub="control plane, outside the sandbox"),
            region("host", "Your machine", cols=1, rows=(2, 5), tag="trusted"),
            region("sbx", "Sandbox", cols=(2, 4), rows=(2, 5), tag="untrusted"),
            region("sup", "Supervisor: Landlock file rules, seccomp, process limits", cols=(2, 4), rows=(2, 5), kind="frame"),
            region("wl", "Workload container (your image)", cols=(2, 3), rows=(2, 4), kind="group"),
            region("net", "Internet", cols=5, rows=(2, 5)),
        ],
        gutters={1: 104, 4: 92}, row_gutters={1: 44}, row_gap=20, col_gap=16,
    )
    edges = [
        edge("policy", "sup", l="enforces"),
        edge("wl", "appr", fs="top", ts="bottom", l="asks for access"),
        edge("sup", "logs", fs="top", ts="bottom", l="reports"),
        edge("prov", "proxy", l="injects keys"),
        edge("hooks", "recv", fs="left", ts="right", l="telemetry"),
        edge("repo", "ws", fs="right", ts="left", ff=0.3, tf=0.3, l="upload"),
        edge("ws", "repo", fs="left", ts="right", ff=0.72, tf=0.72, t="key", l="commits only"),
        edge("ide", "tool", fs="right", ts="left", l="SSH, editor"),
        edge("codex", "proxy", fs="right", ts="left"),
        edge("proxy", "api", fs="right", ts="left", l="allowed"),
        edge("proxy", "reg", fs="right", ts="left", l="allowed"),
        edge("proxy", "git", fs="right", ts="left", t="opt", l="optional"),
        edge("proxy", "else", fs="right", ts="left", t="warn", l="denied"),
    ]
    return render("sandbox_anatomy", "Only commits come back from the sandbox",
                  "Your repo is copied in once; the gateway keeps policy, keys and logs out of the agent's reach",
                  body, edges, legend=["key", "sync", "opt", "warn", "rg-frame"],
                  legend_labels={"key": "The only way back into your repo", "warn": "Blocked by policy",
                                 "rg-frame": "Enforcement boundary"},
                  width=1240, out_dir=OUT, target="docx-landscape", formats=("png", "svg", "drawio", "pdf"))


if __name__ == "__main__":
    anatomy()

#!/usr/bin/env python3
"""Build the README's before/after pictures as HTML pages.

These are drawn illustrations with made-up names, not screenshots of a real server.
Render each page to PNG with a headless browser; see docs/images/src/README.md.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:680px;background:#14161a;color:#dcdee3;padding:20px;
  font:17px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
.panel{border-radius:14px;background:#23262d;border:2px solid #343841;overflow:hidden}
.panel+.panel{margin-top:18px}
.head{display:flex;align-items:center;gap:12px;padding:12px 16px;background:#1b1d22;
  border-bottom:2px solid #343841}
.tag{font-weight:800;font-size:15px;letter-spacing:.08em;padding:4px 12px;border-radius:999px}
.before .tag{background:#5a2b2b;color:#ffc9c9}
.after .tag{background:#1f5136;color:#b9f5cf}
.after{border-color:#2f7a52}
.check .tag{background:#27406e;color:#cfe0ff}
.check .note{background:#1e2c47;color:#cfe0ff}
.quiet{margin:0 0 14px 50px;color:#b4bac5;font-style:italic}
.where{color:#b4bac5;font-size:15px}
.body{padding:16px 16px 8px}
.msg{display:flex;gap:12px;margin-bottom:12px}
.risk{float:right;font-size:13px;font-weight:800;letter-spacing:.05em;border-radius:999px;padding:2px 10px}
.low{background:#1f5136;color:#b9f5cf}.high{background:#5a2b2b;color:#ffc9c9}
.auto{margin-top:8px;border-left:4px solid #2f7a52;background:#1b1d22;border-radius:6px;padding:10px 12px;color:#b9f5cf;font-weight:600}
.av{flex:none;width:38px;height:38px;border-radius:50%;display:grid;place-items:center;
  font-weight:700;color:#fff;font-size:16px}
.you{background:#4f6bd8}.bot{background:#c98a1b}.al{background:#3f9a78}
.name{font-weight:700;color:#fff}
.botchip{font-size:11px;font-weight:700;background:#4f6bd8;color:#fff;border-radius:4px;
  padding:1px 5px;margin-left:6px;vertical-align:2px}
.text{color:#dcdee3}
.card{margin-top:8px;border-left:4px solid #e08a1e;background:#1b1d22;border-radius:6px;
  padding:10px 12px}
.card b{color:#fff}
code,.term{font:15px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
code{background:#111317;border-radius:5px;padding:2px 6px;color:#f1d28c}
.why{color:#c3c8d1;font-size:16px;margin-top:6px}
.btns{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.btn{font-size:16px;font-weight:700;color:#fff;border-radius:6px;padding:6px 11px}
.g{background:#2d8a53}.gr{background:#666c79}.b{background:#4f6bd8}.r{background:#c0443f}
.thread{display:inline-flex;align-items:center;gap:8px;margin-top:8px;background:#1b1d22;
  border:1px solid #3b404a;border-radius:8px;padding:6px 12px;font-size:15px}
.thread b{color:#8fb0ff}.thread span{color:#b4bac5}
.term{background:#0d0f12;border-radius:8px;padding:12px 14px;color:#cfd3da;margin-bottom:14px;
  white-space:pre-wrap}
.term .p{color:#7fd19b}.term .dim{color:#b4bac5}
.ok{color:#7fd19b;font-weight:700}.bad{color:#ff9a94;font-weight:700}
.chan{background:#1b1d22;border-radius:8px;padding:8px 12px;margin:0 0 14px 50px;font-size:15px;
  color:#b4bac5}
.chan b{color:#fff}
.note{margin:0 16px 16px;padding:10px 14px;border-radius:8px;font-weight:600;font-size:16px}
.before .note{background:#3a2424;color:#ffc9c9}
.after .note{background:#1c3a2a;color:#b9f5cf}
.foot{color:#a5abb6;font-size:13px;text-align:right;margin-top:10px}
"""


def msg(who, text, extra=""):
    name, cls, letter, chip = {
        "you": ("You", "you", "Y", ""),
        "alex": ("Alex", "al", "A", ""),
        "bot": ("Hermes", "bot", "H", '<span class="botchip">BOT</span>'),
    }[who]
    return (f'<div class="msg"><div class="av {cls}">{letter}</div><div>'
            f'<div class="name">{name}{chip}</div><div class="text">{text}</div>{extra}</div></div>')


def approval(command, why, risk):
    tag = {"low": "LOW RISK", "high": "RISKY"}[risk]
    return (f'<div class="card"><b>Hermes wants to run a command that needs your OK</b><br>'
            f'<code>{command}</code><span class="risk {risk}">{tag}</span><div class="why">Why it was flagged: {why}</div>'
            '<div class="btns"><span class="btn g">Allow Once</span><span class="btn gr">Allow Session</span>'
            '<span class="btn b">Always Allow</span><span class="btn r">Deny</span></div></div>')


def thread(title, count):
    return f'<div class="thread">🧵 <b>{title}</b><span>{count} messages</span></div>'


def panel(kind, where, body, note):
    label = {"before": "BEFORE", "after": "AFTER", "check": "CHECK"}[kind]
    return (f'<div class="panel {kind}"><div class="head"><span class="tag">{label}</span>'
            f'<span class="where">{where}</span></div><div class="body">{body}</div>'
            f'<div class="note">{note}</div></div>')


# A made-up name and value for the key-masking picture. Kept apart so the pack's own privacy
# scanner, which flags NAME=value pairs, does not mistake the drawing for a real credential.
DEMO_NAME = "SHOP_API_KEY"
DEMO_VALUE = "k9f2-demo-not-a-real-key-71xq"

PAGES = {
    "smart-approvals": (
        panel("before", "approvals: manual",
              msg("you", "Clear the build cache, then delete the old site folder.")
              + msg("bot", "", approval("rm -r ./build/cache", "recursive delete", "low"))
              + msg("bot", "", approval("rm -rf ~/sites/old-site", "recursive delete", "high")),
              "You click Allow on every flagged command.")
        + panel("after", "approvals: smart",
                msg("you", "Clear the build cache, then delete the old site folder.")
                + msg("bot", "", '<div class="auto"><code>rm -r ./build/cache</code>'
                                 '<span class="risk low">LOW RISK</span><br>No click needed. Hermes ran it.</div>')
                + msg("bot", "", approval("rm -rf ~/sites/old-site", "recursive delete", "high")),
                "Low-risk commands just run. Risky ones still ask.")
    ),
    "threads": (
        panel("before", "# command-center",
              msg("you", "Why is the site slow?")
              + msg("alex", "Rename #general to #lobby.")
              + msg("bot", "The server is at 92% CPU. Checking which process.")
              + msg("bot", "Renamed #general to #lobby.")
              + msg("you", "Which process is it?")
              + msg("alex", "Also add a slowmode there."),
              "Every request and every answer lands in one stream.")
        + panel("after", "# command-center",
                msg("you", "Why is the site slow?", thread("Site is slow", 5))
                + msg("alex", "Rename #general to #lobby.", thread("Rename general to lobby", 4)),
                "Each new request opens its own thread. The channel stays a short list.")
    ),
    "admin-actions": (
        panel("before", "stock Hermes",
              msg("you", "Create a private #billing channel that only the Finance role can see.")
              + msg("bot", "I can't create channels or change who can see them. I can list "
                           "channels and roles, read messages, add or remove a role, and open threads."),
              "Hermes can look at your server but can't build or change it.")
        + panel("after", "with the admin pack",
                msg("you", "Create a private #billing channel that only the Finance role can see.")
                + msg("bot", "Created #billing. Everyone else is blocked from viewing it; Finance can.")
                + '<div class="chan">TEXT CHANNELS<br># lobby<br># command-center<br><b>🔒 billing</b></div>',
                "Hermes can create, edit, move and delete channels.")
    ),
    "safe-update": (
        panel("before", "plain update",
              '<div class="term"><span class="p">$</span> hermes update\n'
              '<span class="dim">Update complete!</span></div>'
              + msg("you", "Create a #billing channel.")
              + msg("bot", "I can't create channels."),
              "A plain update wipes the admin actions. Your settings can drift back too.")
        + panel("after", "update guard",
                '<div class="term"><span class="p">$</span> hermes-discord-safe-update\n'
                '<span class="dim">Update complete!</span>\n'
                '<span class="ok">✓</span> admin actions put back\n'
                '<span class="ok">✓</span> your Discord settings put back'
                '</div>'
                + msg("you", "Create a #billing channel.")
                + msg("bot", "Created #billing."),
                "One command updates Hermes and puts the pack's changes back.")
    ),
    "channel-lock": (
        panel("before", "# lobby",
              msg("you", "@Hermes clean up the old channels.")
              + msg("bot", "On it. Which channels should go?"),
              "Hermes answers in any channel where it is mentioned.")
        + panel("after", "# lobby",
                msg("you", "@Hermes clean up the old channels.")
                + '<div class="quiet">No answer here. Hermes only works in # command-center.</div>',
                "Hermes only answers in the channels you named.")
    ),
    "secret-masking": (
        panel("before", "masking off",
              msg("you", "Show me the settings file for the shop site.")
              + msg("bot", "Here it is:<br><code>" + DEMO_NAME + "=" + DEMO_VALUE + "</code>"),
              "A key sitting in a file gets pasted into the chat.")
        + panel("after", "masking on",
                msg("you", "Show me the settings file for the shop site.")
                + msg("bot", "Here it is:<br><code>SHOP_API_KEY=***</code>"),
                "Keys are masked before they reach the chat.")
    ),
    "doctor": (
        panel("check", "discord-pack-doctor.py",
              '<div class="term"><span class="p">$</span> python scripts/discord-pack-doctor.py\n'
              'patch=hermes-discord-admin.patch state=<span class="ok">applied</span>\n'
              'free_response_channel_count=1\n'
              'allowed_channel_restriction=true\n'
              'approvals_mode=smart\n'
              'status=<span class="ok">ready</span></div>',
              "One command tells you if everything is in place. It never prints your IDs.")
    ),
}

for name, body in PAGES.items():
    page = (f'<!doctype html><html><head><meta charset="utf-8"><title>{name}</title>'
            f'<style>{CSS}</style></head><body>{body}'
            '<div class="foot">Illustration with made-up names</div></body></html>')
    (HERE / f"{name}.html").write_text(page)
    print(name)

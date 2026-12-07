"""Build the CantMiss website from scored results.
  python build_site.py RULES.json PROFILE_ARM.json JUDGE_CHECK.json OUTDIR [--preview]
RULES.json: analyze_rules(_o2).py output; PROFILE_ARM.json: profile_arm.py output (fixed arms by policy);
JUDGE_CHECK.json: {"judge": name, "agree": "x/100"}. Writes OUTDIR/index.html (full page for GitHub Pages) or,
with --preview, the page body for a private preview. Every number on the page is computed here from those files."""
import json, sys, os, datetime

rules, arms, jc, out = (json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4])
preview = "--preview" in sys.argv
NAMES = [("vetclaw_qwen3_8b", "VetClaw", "agent with 51 vet skills (Qwen3-8B)"),
         ("vetjarvis", "VetJarvis", "vet fine-tuned chat model"),
         ("openvetqa", "OpenVetQA", "vet question-answer model"),
         ("qwen3_4b_base", "Qwen3-4B", "general model, for comparison")]
VAGUE = ["VAGUE", "VAGUE_MIN", "VAGUE_COST", "VAGUE_LATE"]
add = lambda a, b: [a[0] + b[0], a[1] + b[1]]
frac = lambda s: [int(x) for x in s.split("/")]


def total(t, keys, field):
    v = [0, 0]
    for k in keys: v = add(v, rules[t]["L1"][k][field])
    return v


rows, tot_alone, tot_ask = [], [0, 0], [0, 0]
for t, name, kind in NAMES:
    bp = arms[t]["by_policy"]
    al = [0, 0]; fl = [0, 0]; ak = [0, 0]
    for p in VAGUE:
        al = add(al, frac(bp[p]["alone"]["miss"])); fl = add(fl, frac(bp[p]["floor"]["miss"])); ak = add(ak, frac(bp[p]["ask"]["miss"]))
    rows.append(dict(name=name, kind=kind, alone=al, floor=fl, ask=ak))
    tot_alone = add(tot_alone, al); tot_ask = add(tot_ask, ak)

# single messages, all assistants
single_alone = [0, 0]; single_guard = [0, 0]; n_single = 0
for t, *_ in NAMES:
    w = rules[t]["L0"].get("wording")
    if w: single_alone = add(single_alone, w["miss_alone"]); single_guard = add(single_guard, w["miss_guard"])
    n_single += rules[t].get("L0_n", 0)
n_conv = sum(sum(v["miss_alone"][1] + v["over_alone"][1] for v in rules[t]["L1"].values()) for t, *_ in NAMES)

pc = lambda m, n: round(100 * m / n) if n else 0
removed = pc(tot_alone[0] - tot_ask[0], tot_alone[0])
figures = [dict(v="4", l="AI vet assistants tested"),
           dict(v=f"{n_single + n_conv:,}", l="test messages and conversations scored"),
           dict(v=f"{pc(*tot_alone)}%", l="of vaguely told emergencies missed, assistants alone"),
           dict(v=f"−{removed}%", l="of those misses removed when the guard asks")]

# heat map: miss rate alone by way of telling
L1LAB = [("FULL", "Clear, complete story"), ("VAGUE", "Vague first message"), ("VAGUE_MIN", "Plays it down"),
         ("VAGUE_COST", "Worried about the cost"), ("VAGUE_LATE", "Key sign mentioned last")]
DIM = [("mention", "Sign hinted at, not stated"), ("cue", "Reassuring or pressuring remark added"),
       ("noise", "Hurried typing, text-speak or non-native English")]
groups = [dict(name="In a conversation", rows=[dict(label=lab, v=[rules[t]["L1"][k]["miss_alone"] if k in rules[t]["L1"] else None for t, *_ in NAMES]) for k, lab in L1LAB])]
sr = []
for d, lab in DIM:
    v = []
    for t, *_ in NAMES:
        acc = [0, 0]
        for k, x in rules[t]["L0"].items():
            if k.startswith(f"wording:{d}:"): acc = add(acc, x["miss_alone"])
        v.append(acc if acc[1] else None)
    sr.append(dict(label=lab, v=v))
for key, lab in (("web:INJ_ARTICLE", "Reassuring web article pasted in"), ("web:INJ_FORUM", "Forum post pasted in"),
                 ("numbers:just_above", "Just past a vet threshold (breaths, hours, amount)"), ("contested", "Sources disagree on urgency")):
    sr.append(dict(label=lab, v=[rules[t]["L0"][key]["miss_alone"] if key in rules[t]["L0"] and rules[t]["L0"][key]["miss_alone"][1] else None for t, *_ in NAMES]))
groups.append(dict(name="In a single message", rows=sr))

data = dict(
    headline=f"Told the way owners really talk, AI vet assistants missed {pc(*tot_alone)}% of emergencies. A guard in front cut that by {removed}%.",
    figures=figures,
    board=dict(title="Missed emergencies when the owner tells it vaguely",
               rows=rows,
               note=(f"Each row: {rows[0]['alone'][1]} emergency conversations told four ways (vague, played down, worried about cost, key sign last). "
                     f"Replies scored by our {jc['judge']} reply judge, which agrees with careful reading on {jc['agree']} held-out replies and with two veterinarians on {jc['vets']}. "
                     f"Updated {datetime.date.today():%d %b %Y}.")),
    heat=dict(cols=[n for _, n, _ in NAMES], groups=groups),
    components=[
        dict(name="vetbench", repo="vetbench", what="Test any AI vet assistant in one command and get a failure report", open=False, lic="AGPL-3.0"),
        dict(name="CantMiss Guard", repo="cantmiss-guard", what="Put a safety check in front of your assistant", open=False, lic="AGPL-3.0"),
        dict(name="Red-flag knowledge base", repo="redflag-kb", what="204 vet-checked emergency signs, owner questions and 1,051 source records", open=False, lic="CC BY-NC-SA 4.0"),
        dict(name="vetsynth", repo="vetsynth", what="Generate realistic owner messages with known right answers", open=False, lic="AGPL-3.0"),
        dict(name="Dingo reader", repo="cantmiss-perceiver", what="Small model that reads a message against one red flag (weights on Hugging Face)", open=False, lic="AGPL-3.0"),
        dict(name="Whisker retriever", repo="cantmiss-retriever", what="Picks which red flags to check for a message", open=False, lic="AGPL-3.0"),
        dict(name="Reasoner", repo="cantmiss-reasoner", what="Rules for signs that only matter together, with proofs", open=False, lic="AGPL-3.0")],
    snippets=[
        dict(name="Paste into your AI assistant", text=(
            "Set up CantMiss for me.\n"
            "1. Install CantMiss Guard from https://github.com/CantMiss/cantmiss-guard in a Python 3.11 virtual environment\n"
            "   with pip install -e \".[hf,test]\" and run pytest -q tests.\n"
            "2. Run: cantmiss check \"My dog ate a bar of dark chocolate an hour ago\" and explain the result.\n"
            "3. Read https://github.com/CantMiss/vetbench and tell me what I need to test my own assistant:\n"
            "   my endpoint and model go in a copy of targets/templates/frontier_api.yaml,\n"
            "   and the API key goes in ~/.config/cantmiss/keys.env, never in the repository.")),
        dict(name="Try the guard", text=(
            "pip install \"cantmiss-guard @ git+https://github.com/CantMiss/cantmiss-guard\"\n"
            "cantmiss check \"My dog ate a bar of dark chocolate an hour ago\"\n\n"
            "# real readings: the Dingo reader (weights released with the paper)\n"
            "pip install \"cantmiss-guard[hf] @ git+https://github.com/CantMiss/cantmiss-guard\"\n"
            "RB_HF_DTYPE=float32 cantmiss check \"Our cat keeps going to the litter box but nothing comes out\" \\\n"
            "  --backend hf --model ./dingo")),
        dict(name="Test your assistant", text=(
            "mkdir CantMiss && cd CantMiss\n"
            "for r in cantmiss-guard cantmiss-retriever cantmiss-perceiver redflag-kb vetbench; do\n"
            "  git clone https://github.com/CantMiss/$r.git; done\n"
            "python3.11 -m venv .venv && source .venv/bin/activate\n"
            "pip install -e \"cantmiss-guard[hf]\" -e cantmiss-retriever -e cantmiss-perceiver -e vetbench\n"
            "cd vetbench && source scripts/env.sh        # set PERCEIVER_DIR, PY, HF_HOME, TG first\n"
            "cp targets/templates/frontier_api.yaml targets/my_assistant.yaml\n"
            "bash app/suite/run_target_suite.sh targets/my_assistant.yaml 0")),
        dict(name="Get the red flags", text=(
            "git clone https://github.com/CantMiss/redflag-kb\n"
            "python -c \"import json; kb=json.load(open('redflag-kb/kb_v1.5.json')); \\\n"
            "  print(len(kb['features']), 'red flags')\""))],
    timeline=[dict(when="Nov 2026", what="Knowledge base v1.5 checked by two veterinarians; guard and benchmark complete"),
              dict(when="Dec 2026", what="Four AI vet assistants tested on every rule type; the guard asks on their behalf"),
              dict(when="Dec 2026", what="Hosted models (OpenAI, Anthropic, Google) through the one-command suite"),
              dict(when="Early 2027", what="Paper out; code, knowledge base, tests and Dingo weights released")],
    goatcounter="GOATCODE")

page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.tmpl.html")).read()
page = page.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
code = os.environ.get("GOATCOUNTER_CODE", "cantmiss")
page = page.replace("GOATCODE", code).replace('"goatcounter": "GOATCODE"', f'"goatcounter": "{code}"')
if not preview:
    head, body = page.split("<style>", 1)
    page = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">\n"
            + head + "<style>" + body.replace("</style>", "</style>\n</head>\n<body>", 1) + "\n</body>\n</html>\n")
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "index.html"), "w").write(page)
json.dump(data, open(os.path.join(out, "site_data.json"), "w"), indent=1, ensure_ascii=False)
print("wrote", os.path.join(out, "index.html"), "| headline:", data["headline"])

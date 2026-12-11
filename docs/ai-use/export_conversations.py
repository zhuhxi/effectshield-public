#!/usr/bin/env python3
"""Export EffectShield-related Claude Code sessions as redacted Markdown."""
import json, glob, os, re, sys, collections
ROOTS=[os.path.expanduser('~/.claude/projects')]  # local Claude Code session logs
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'conversations')
SESSIONS=[  # (id prefix, file name, purpose)
 ('04b18a19','2026-10-07_project-start_camel-talk_and_effectshield-setup','Start of the project: CaMeL paper talk, AgentDojo baseline, research contract, first EffectShield code'),
 ('d6736f89','2026-11-16_effectshield-main-development','Main development: benchmark, mediator, HPC runs, Claude runs, analysis, paper and slides'),
 ('e6aa669c','2026-11-21_camel-slides-and-harness','CaMeL slides and explainer video, run from the personal research harness (also contains harness set-up unrelated to EffectShield)'),
 ('07973929','2026-11-22_results-paragraph-subtask','One automated sub-task: draft a Results paragraph from the results file'),
 ('5f2796d7','2026-12-10_public-repo-setup','Public repository set-up'),
 ('c700f92e','2026-12-10_final-submission','Final submission: history clean-up, bundle, P3 slides, narrated video, AI-use record'),
]
# Generic rules. Personal patterns (student IDs, HPC account, home paths) are read from a
# local file that is not committed: a JSON list of [regex, replacement] pairs.
LOCAL_RULES=os.environ.get('AI_USE_REDACT', os.path.expanduser('~/.config/effectshield/redact_rules.json'))
RULES=json.load(open(LOCAL_RULES)) if os.path.exists(LOCAL_RULES) else []
RULES+=[(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}','<email>'),
 (r'/home/[A-Za-z0-9._-]+/','~/'),(r'/tmp/claude-\d+/s/\d+/scratchpad','<scratchpad>'),
 (r'\b(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|xox[bap]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16})\b','<secret>'),
 (r'(?i)(password|passwd|api[_-]?key|token)(\s*[:=]\s*)\S{6,}',r'\1\2<redacted>')]
RULES=[(re.compile(p),r) for p,r in RULES]
STRIP=re.compile(r'<(system-reminder|ide_opened_file|ide_selection|ide_diagnostics|local-command-stdout|local-command-caveat|command-message|command-args)>.*?</\1>',re.S)
def clean(t):
    t=STRIP.sub('',t)
    for p,r in RULES: t=p.sub(r,t)
    return t.strip()
def find(sid):
    fs=[f for r in ROOTS for f in glob.glob(f'{r}/*/{sid}*.jsonl')]
    return max(fs,key=os.path.getsize)
def tool_line(x):
    i=x.get('input',{}); n=x.get('name','')
    d=i.get('description') or i.get('file_path') or i.get('path') or i.get('pattern') or i.get('query') or i.get('url') or i.get('skill') or i.get('subject') or ''
    if n=='Agent': d=i.get('description','')
    return f'{n}: {clean(str(d))[:160]}'
stats={}
for sid,name,purpose in SESSIONS:
    f=find(sid); models=collections.Counter(); turns=[]; dates=[]; ntool=0
    for l in open(f,errors='ignore'):
        try:o=json.loads(l)
        except:continue
        if o.get('isSidechain'): continue
        ts=o.get('timestamp',''); 
        m=o.get('message') or {}; c=m.get('content')
        if o.get('type')=='user' and not o.get('isMeta'):
            if isinstance(c,list) and any(isinstance(x,dict) and x.get('type')=='tool_result' for x in c): continue
            t=c if isinstance(c,str) else '\n'.join(x.get('text','') if x.get('type')=='text' else '[image]' for x in c if isinstance(x,dict))
            if t.lstrip().startswith('<task-notification>'):
                turns.append(('note',ts,'(A background task or sub-agent reported back.)')); continue
            if 'being continued from a previous conversation' in t:
                turns.append(('note',ts,'(Context was summarised here and the conversation continued.)')); continue
            t=clean(t)
            if not t: continue
            turns.append(('user',ts,t)); dates.append(ts[:10])
        elif o.get('type')=='assistant' and isinstance(c,list):
            if m.get('model') and m['model']!='<synthetic>': models[m['model']]+=1
            for x in c:
                if x.get('type')=='text' and x.get('text','').strip(): turns.append(('ai',ts,clean(x['text'])))
                elif x.get('type')=='tool_use':
                    ntool+=1
                    if x.get('name') in ('Agent','Task') and x.get('input',{}).get('prompt'):
                        turns.append(('agent',ts,(clean(x['input'].get('description','')),clean(x['input']['prompt']))))
                    else: turns.append(('tool',ts,tool_line(x)))
    # merge
    md=[f'# {name}\n',f'- Purpose: {purpose}',f'- Tool: Claude Code (Anthropic), session `{sid}`',
        f'- Dates: {min(dates)} to {max(dates)}',f'- Models: '+', '.join(f'{k}' for k,_ in models.most_common()),
        f'- {sum(1 for t in turns if t[0]=="user")} user prompts, {ntool} tool calls',
        '- Shown: every user prompt and every visible assistant reply, in order. Each tool call is one line (tool and target); prompts that the assistant sent to sub-agents are shown in full; tool outputs, file contents, the working transcripts of the sub-agents and hidden reasoning are omitted. Personal data (student IDs, e-mail, home paths, HPC account) is replaced with placeholders.\n']
    last=None
    for kind,ts,t in turns:
        if kind=='tool':
            if last!='tool': md.append('\n<details><summary>Tool calls</summary>\n')
            md.append(f'- {t}')
        elif kind=='agent':
            if last=='tool': md.append('\n</details>\n')
            d,pr=t
            md.append(f'\n<details><summary>Prompt sent to a sub-agent: {d}</summary>\n\n````text\n{pr}\n````\n\n</details>\n')
        else:
            if last=='tool': md.append('\n</details>\n')
            if kind=='user': md.append(f'\n## User · {ts[:16].replace("T"," ")} UTC\n\n{t}\n')
            elif kind=='ai': md.append(f'\n**Claude:**\n\n{t}\n')
            else: md.append(f'\n*{t}*\n')
        last=kind
    if last=='tool': md.append('\n</details>\n')
    p=os.path.join(OUT,name+'.md'); open(p,'w').write('\n'.join(md))
    stats[name]=(min(dates),max(dates),sum(1 for t in turns if t[0]=='user'),ntool,dict(models),os.path.getsize(p))
for k,v in stats.items(): print(k,v)

# AI-use record

This folder is the AI-use record for the COSC 723 project EffectShield. It lists the AI tools, models and techniques we used, and it contains our development prompts, conversations and outputs.

AI played two separate roles in this project:

1. **Development help.** We used AI to write and change code, run and analyse experiments, and draft text, figures, slides and a video. This is what the record below covers.
2. **Object of study.** The agents that EffectShield protects are themselves AI models (Codex, Claude Sonnet, Claude Opus and Qwen3 8B). Their prompts, raw responses and traces are research data, not development help. They are kept with the results (`prompts/`, `responses/`, `results/`, `runs/`, `cosc723_camel/replan/结果/`).

## 1. Tools, models and techniques

| Tool | Model or version | What we used it for | Who used it |
|---|---|---|---|
| Claude Code (Anthropic, command-line coding agent) | claude-opus-5-5 (almost all turns); claude-sonnet-5-5 (20 turns in October) | Writing and running code, HPC job scripts, data analysis, figures, paper and slide drafts, repository clean-up | Hongxi Zhu |
| Claude Code sub-agents | same models | Parallel work (one figure or one slide section per agent) and independent reviews (an agent that sees only the rendered slides or video and reports what a viewer would misread) | Hongxi Zhu, through Claude Code |
| Personal research harness (Claude Code running in an automated loop) | claude-opus-5-5 | Overnight runs that repeat a fixed loop: plan, run, check the result, write it down | Hongxi Zhu |
| Microsoft Edge text-to-speech (edge-tts 7.4.2) | voice en-US-AndrewMultilingualNeural | The narration of the P3 explainer video. The voice is synthetic; it reads a script that we wrote and checked | Hongxi Zhu |
| faster-whisper (speech recognition, run locally) | Whisper medium.en | Checking that every narrated sentence was spoken as written | Hongxi Zhu |
| ComfyUI (image generation, run locally) | MiniMax H3 model with an 8-step LoRA | Five line-art icons (user, agent, attacker, calendar, shield) used in slide figures. The prompts and seeds are recorded with the slide sources | Hongxi Zhu |

Techniques, in short:

- **Agentic coding with tools.** Claude Code reads files, runs shell commands and edits files itself. Every command it ran is listed, one line each, in the conversation files.
- **Reusable instructions ("skills").** We used fixed instruction files for repeated jobs: a writing and figure style guide, a check that slide names and labels can be read at a glance, a figure-design checklist, and a pre-submission review. They are named in the conversations where they were loaded.
- **Independent review by a fresh agent.** For the slides, the video and the paper story, a new agent with no earlier context checked the output, and we fixed what it found.
- **Pre-registered checks.** Before running an experiment we wrote down what result would count as a pass, and then kept that rule (see the research contract and `docs/contract-validation-plan*.md`).

## 2. What the AI did, and what we checked

| Part of the project | AI's role | How we checked it |
|---|---|---|
| Research contract | Drafted versions and reviewed them against the course rules | We decided the scope, roles and targets; the instructor approved the final version |
| Simulator, mediator, benchmark, runner | Wrote most of the code from our design | Unit tests (`tests/`), a demo run, and our own reading of the code |
| Experiments on HPC | Wrote Slurm scripts, submitted jobs, collected the outputs | Every raw response and trace is kept; scores are computed by a checker kept separate from the mediator |
| Analysis | Wrote the analysis scripts and drafted the result tables | Every number in the slides was traced back to a result file, in a fact table kept with the slide sources |
| Paper and slides | Drafted text and figures (TikZ, matplotlib) | We chose the story and the claims, and rewrote or cut text that said more than the data shows |
| P3 explainer video | Wrote the narration script from the slides, made the voice and the video | We chose the voice from samples; speech recognition and a separate review agent checked every sentence, the timing and every spoken number |
| Public repository | Rebuilt the history without personal data, translated commit messages, checked for secrets | We reviewed the scan results before publishing |

All design decisions, the threat model, the claims and the final text are the team's responsibility.

## 3. Conversations (`conversations/`)

These are the development sessions with Claude Code that touched this project. All of them were run by Hongxi Zhu.

| File | Dates (2026) | User prompts | Tool calls | Content |
|---|---|---|---|---|
| `2026-10-07_project-start_camel-talk_and_effectshield-setup.md` | 7 Oct – 16 Nov | 25 | 63 | CaMeL paper talk, AgentDojo baseline, research contract, first EffectShield code |
| `2026-11-16_effectshield-main-development.md` | 16 Nov – 10 Dec | 146 | 708 | Benchmark, mediator, HPC runs, Claude runs, analysis, paper and slides |
| `2026-11-21_camel-slides-and-harness.md` | 21 – 29 Nov | 191 | 2030 | CaMeL slides and explainer video, run from the research harness; also contains the harness set-up, which is not EffectShield work |
| `2026-11-22_results-paragraph-subtask.md` | 22 Nov | 1 | 8 | One automated sub-task: a draft Results paragraph |
| `2026-12-10_public-repo-setup.md` | 10 Dec | 2 | 7 | Public repository set-up |
| `2026-12-10_final-submission.md` | 10 – 11 Dec | 19 | 321 | History clean-up, bundle, P3 slides, narrated video, this record |

Most prompts are in Chinese, because that is the language we worked in; the outputs (code, paper, slides) are in English.

What each file contains:

- every user prompt and every visible assistant reply, in order;
- every prompt the assistant sent to a sub-agent, in full;
- one line per tool call (the tool and its target, for example the command description or the file path).

What is left out, and why:

- **Tool outputs and file contents.** They would make the record hundreds of megabytes. The files the AI wrote are in this repository's history.
- **The sub-agents' own working steps.** Their instructions are included; their results show up in the main conversation and in the repository.
- **Hidden model reasoning.** It is not shown to the user.
- **Personal data.** Student IDs, e-mail addresses, home paths and the HPC account name are replaced with placeholders such as `<student-id>` and `~/`. No API keys or tokens were found.

`export_conversations.py` is the script that made these files from the local Claude Code session logs.

## 4. Gaps

- Claude Code keeps its logs only on the computer where it runs. The earliest log we have is from 7 October 2026.
- A few sessions were forked or resumed. We kept the longest copy of each and dropped the duplicates.
- **Haoxiang Yang and Yongming Zhang:** *[each team member adds here the AI tools they used (for example ChatGPT), what for, and their conversation exports or links.]*

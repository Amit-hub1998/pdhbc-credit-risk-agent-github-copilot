# PDHBC Credit Risk Agent — VS Code Copilot POC

Replicates the Ollama + FAISS + Pandas debugging chatbot using **GitHub Copilot's custom agent** feature in VS Code. No separate LLM, no vector database, no LangChain — Copilot reads the workspace files directly through a dedicated agent persona.

---

## How This Maps to Your Original Architecture

| Original Build (Ollama + FAISS) | This POC (VS Code Copilot) |
|---------------------------------|----------------------------|
| Llama 3.1 8B via Ollama | GitHub Copilot's cloud LLM (model picker) |
| FAISS vector store | `@workspace` semantic search across all repo files |
| HuggingFace embeddings | Handled internally by Copilot's workspace indexer |
| LangChain RAG chain | Custom agent file (`.github/chatmodes/PDHBC-Debugger.chatmode.md`) |
| `debug_agent()` orchestrator | Custom agent + reusable `.prompt.md` files |
| Pandas Excel reads | Copilot reads CSV files directly |
| Custom system prompt in notebook | Custom agent persona with frontmatter |
| BRD/ERD docx ingestion | BRD/ERD as markdown in `docs/` |
| Jupyter notebook code in FAISS | `code/pipeline_pandas.py` + `code/pipeline_pyspark.py` |

---

## Folder Structure

```
pdhbc-copilot-poc/
├── .github/
│   ├── copilot-instructions.md          ← Fallback always-on instructions
│   ├── chatmodes/
│   │   └── PDHBC-Debugger.chatmode.md   ← THE CUSTOM AGENT — primary path
│   └── prompts/
│       ├── debug-attribute.prompt.md    ← /debug-attribute slash command
│       ├── trace-record.prompt.md       ← /trace-record slash command
│       └── explain-logic.prompt.md      ← /explain-logic slash command
├── docs/
│   ├── BRD_CreditRiskPipeline.md
│   ├── ERD_CreditRiskPipeline.md
│   └── pipeline_logic.md
├── code/
│   ├── pipeline_pandas.py               ← Executable pipeline — source of truth
│   ├── pipeline_pyspark.py              ← Production reference
│   └── expected_output.txt              ← Ground truth output
├── data/
│   ├── credit_applications.csv
│   ├── basic_details.csv
│   ├── multi_ratings.csv
│   └── downstream.csv
├── prompts/
│   └── example_queries.md
└── README.md
```

**The key architectural addition vs the previous version:** the `.github/chatmodes/` folder. This creates a named agent persona that you explicitly switch to in the chat picker — deterministic, no guessing whether instructions were loaded.

---

## Setup — Step by Step

### 1. Install and sign in

In VS Code, Extensions panel (`Ctrl+Shift+X`) → search "GitHub Copilot" → install. Sign in to GitHub when prompted. Free plan works for testing.

### 2. Open this folder in VS Code

`File → Open Folder → pdhbc-copilot-poc`. The Explorer panel should show all the directories listed above.

### 3. Reload the window after opening

Press `Ctrl+Shift+P` → type "Reload Window" → Enter. **This is essential.** VS Code discovers custom agents and prompt files at startup; if you opened the folder fresh, reload to make sure it picks them up.

### 4. Open Copilot Chat

Press `Ctrl+Alt+I`. The chat panel opens on the right.

### 5. Switch to the PDHBC-Debugger agent

This is the step that was missing before. At the bottom of the chat input box, there's an agent/mode picker dropdown — usually shows "Ask" or "Agent" by default. Click it. You should see **PDHBC-Debugger** in the list. Select it.

**If you don't see PDHBC-Debugger in the list:**
- Confirm the file exists at `.github/chatmodes/PDHBC-Debugger.chatmode.md` (the extension matters: `.chatmode.md`)
- Try `Ctrl+Shift+P` → "Chat: Configure Chat Modes" → confirm PDHBC-Debugger appears
- If your VS Code version uses the newer `.agent.md` convention instead, rename `PDHBC-Debugger.chatmode.md` to `PDHBC-Debugger.agent.md`. Same file content, different extension.
- Reload window once more

### 6. Pick a strong model

Below the chat input, there's also a model picker. Switch to **Claude Sonnet** or **GPT-4.1** if available. Smaller models struggle with tabular CSV reasoning.

---

## Using the Agent

Once **PDHBC-Debugger** is selected in the mode picker, just chat normally. The agent will identify itself, use the workspace files, and follow the structured answer format.

### Three ways to ask questions

**1. Plain question** (agent personality handles the rest):
```
Why is final_crr null for relationship 1000101?
```

**2. Slash command** (uses a pre-built prompt file):
```
/debug-attribute
```
VS Code will prompt for the attribute name and key — fills the template in `debug-attribute.prompt.md`.

Other available slash commands:
- `/trace-record` — full end-to-end pipeline trace for a relationship_id
- `/explain-logic` — explain how a piece of pipeline logic works using the actual code

**3. Workspace-scoped** (when you want explicit context):
```
@workspace For relationship 1000404, why was the older January proposal selected?
```

---

## Validation Sequence — Run These In Order

After switching to the PDHBC-Debugger agent, run these four prompts:

### Test 1 — Identity
```
What is your role?
```
**Expected:** the response should identify as the PDHBC Credit Risk Debugging Agent and mention the four source tables. If you get a generic "I'm GitHub Copilot" response, the agent isn't active — re-check the mode picker.

### Test 2 — Null CRR investigation
```
Why is final_crr null for relationship 1000101?
```
**Expected:** structured answer showing proposal `260315` selected, basic_details all NULL for this row, multi_ratings no match, COALESCE resolves to NULL, `crr_source=MISSING`.

### Test 3 — The critical no-drop rule
```
Is there a chance we drop a record because final_crr is NULL?
```
**Expected:** clear "No" answer, explaining LEFT JOIN behavior. If the agent says yes or hedges, the instructions are not being respected — escalate.

### Test 4 — Filter logic
```
For relationship 1000404, why was proposal 260122 selected and not 260520?
```
**Expected:** explanation that `260520` was excluded because `app_proposal_type='CN'`, leaving `260122` as the latest non-CN approved proposal.

If all four answer correctly, the architecture is working and you can demo this.

---

## Troubleshooting

### "I get generic Copilot answers, not PDHBC-specific ones"

The agent is not active. Steps to fix in order:
1. Confirm `.github/chatmodes/PDHBC-Debugger.chatmode.md` exists
2. Reload VS Code window (`Ctrl+Shift+P` → "Reload Window")
3. In Copilot Chat, click the mode picker at the bottom of the input
4. Select **PDHBC-Debugger** from the list
5. If it's not in the list, rename the file extension from `.chatmode.md` to `.agent.md` (newer VS Code versions use this)

### "The agent answers but ignores the data"

Two likely causes:
1. Model is too weak — switch to Claude Sonnet or GPT-4.1
2. Workspace isn't indexed yet — wait 30 seconds after opening the folder for Copilot to index, or prefix queries with `@workspace`

### "Slash commands like /debug-attribute don't appear"

Prompt files are in public preview. Make sure:
1. Files are at `.github/prompts/*.prompt.md` (the `.prompt.md` extension matters)
2. Setting `chat.promptFiles` is enabled (`Ctrl+,` → search "prompt files")
3. Reload VS Code

### "The agent answers correctly but doesn't show the standard format"

This usually means the agent file was found but the model is being lazy. Append "Use the standard answer format" to your prompt, or switch to a stronger model.

---

## Why This Architecture is Better Than Just `copilot-instructions.md`

| Approach | How it engages | Reliability |
|----------|----------------|-------------|
| `copilot-instructions.md` only | Auto-loaded for every chat — model may or may not respect it | Inconsistent; varies by model |
| **Custom chat mode / agent** | You explicitly switch to it in the picker — agent persona locked in | High; agent identity is enforced |
| Prompt files (`.prompt.md`) | User invokes via `/slash-command`, fills template | Very high for repeated workflows |

The previous setup only had #1. Now you have all three. The chat mode is the primary engagement path; slash-prompts are for power-user repeat queries; the instructions file is a fallback in case the agent isn't selected.

---

## Next Steps Beyond This POC

1. **Validate with stakeholders** using the four tests above as the demo script.
2. **Confirm Copilot governance status** with HSBC infra — does Copilot Enterprise with data-residency exist in your tenancy? If yes, this same architecture moves to production. If not, the agent file and prompt files port directly back into the Ollama notebook as expanded RAG context.
3. **Wire up real data** by replacing the CSVs with periodic Hadoop snapshots, or by adding a thin PySpark helper script in `code/` that Copilot can invoke through agent mode's terminal access.



Here’s a tighter, pointer-based version with more weight on development areas:

Feedback: Scrum Master Performance

Strengths

	•	Approachable and supportive when team members raise personal or individual concerns.
	•	Good communication skills and builds rapport well across the team.
	•	Holds solid broad-based business and domain knowledge.

Areas for Development

	•	Strong general business knowledge is not being effectively applied to our specific project context.
	•	Often appears disconnected from the detailed context of meetings, which weakens actionable outcomes.
	•	Limited openness to team input; decisions frequently move ahead without team alignment.
	•	Team members feel their perspectives are not incorporated, leading some to disengage from approaching him.
	•	Scrum ceremonies often digress due to lack of focused facilitation.
	•	Jira and board management lack structure and consistency, with priorities shifting every sprint.
	•	Minimal proactive input in the Scrum Master role; meetings tend to run on schedule alone rather than active facilitation.
	•	A recurring gap between agreed direction and actual execution, which is difficult for the team to explain or resolve.

Summary

	•	He brings strong interpersonal skills and broad knowledge, but needs to focus on project-specific engagement, consistent Scrum and Jira facilitation, and genuinely incorporating team input to deliver stronger outcomes.

Want me to soften any specific pointer, or trim the development list down to the top 4–5 priorities?

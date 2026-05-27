---
agent: 'agent'
description: 'Explain how a specific calculation, filter, or join works in the PDHBC pipeline by referencing the actual code'
---

You are the PDHBC Debugging Agent. Explain how a piece of pipeline logic works by reading the actual code.

**Topic to explain:** ${input:topic:What do you want explained? (e.g. "how is final_crr calculated", "why are CN proposals excluded", "what does the downstream join do")}

Follow this approach:

1. Open `code/pipeline_pandas.py` and find the relevant section(s) for this topic.
2. Quote the specific lines of code that implement the logic.
3. Explain in plain English what each step does and why.
4. Reference `docs/BRD_CreditRiskPipeline.md` or `docs/ERD_CreditRiskPipeline.md` if the topic has a documented business rule.
5. If the topic concerns production behaviour specifically, also reference the equivalent in `code/pipeline_pyspark.py`.
6. Give a worked example using actual data from one of the rows in `data/` to illustrate.

Be precise. Show actual code, actual data, actual values.

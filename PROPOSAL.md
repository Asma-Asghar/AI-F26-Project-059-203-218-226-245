# FindMate – Intelligent Campus Lost & Found Agent

## Team

| Name | Roll Number | GitHub |
|---|---|---|
| Abdullah Subhani | 24014119-059 | https://github.com/subhaniabdullah71-cmd |
| Abdul Rehman | 24014119-203 | https://github.com/ar0790524-byte |
| Umair Bajwa | 24014119-218 | https://github.com/ubajwa658-maker |
| Sufyan Ashraf | 24014119-226 | https://github.com/SheraRajpoot |
| Asma Asghar | 24014119-245 | https://github.com/Asma-Asghar |

## Idea
One sentence: Research Paper Assistant is an intelligent AI agent that searches, analyzes, ranks, and summarizes academic research papers according to the user’s selected research topic.

Who uses it and why: University students, researchers, and teachers can use Research Paper Assistant to discover relevant academic papers for assignments, projects, and research. Finding useful research papers manually is time-consuming, especially when dealing with a large number of publications. Our agent simplifies this process by automatically collecting papers, identifying relevant results, removing duplicates, and generating concise summaries to help users understand research more efficiently.





## Agent Design

**What it perceives (input):** [Where does it get information? A website, files, an API, the user?]

**How it decides:** [Rules, calculations, a model, a search? Be specific.]

**What it does (output / action):** [What does it produce or change?]

### Diagram

<!-- Replace this starter with your own flowchart (steps and decisions). One clear flowchart is enough. -->

```mermaid
flowchart TD
    A["User starts the agent"] --> B["Perceive: fetch data from website / API / files"]
    B --> C{"Decide: condition or rule?"}
    C -- "Yes" --> D["Act: take action A"]
    C -- "No" --> E["Act: take action B"]
    D --> F["Show / save result"]
    E --> F
```

## Tools and Libraries

| Need              | What we will use                        |
| ----------------- | --------------------------------------- |
| [Getting data]    | [e.g. requests, BeautifulSoup]          |
| [Processing]      | [e.g. Pandas, NumPy]                    |
| [Decision making] | [e.g. rules, a local model, OpenRouter] |
| [Output]          | [e.g. terminal, a file, Pygame window]  |

**How to run it:** [The exact commands someone would type after cloning, for example `pip install -r requirements.txt` then `python main.py`.]

## Constraints Check

- [ ] Runs from a Python script on a local computer
- [ ] Does not use n8n, Zapier, GitHub Actions or a hosting service
- [ ] Setup steps will be in the README and `requirements.txt` is included
- [ ] No API keys are committed (`.env` is in `.gitignore`, `.env.example` is included)
- [ ] Can be shown working in about five minutes

## Plan

| Milestone | Goal                                              | Owner    |
| --------- | ------------------------------------------------- | -------- |
| 1         | [Smallest version that runs end to end]           | [Name]   |
| 2         | [Main feature]                                    | [Name]   |
| 3         | [Second feature or polish]                        | [Name]   |
| 4         | [README, testing on a fresh clone, demo practice] | Everyone |

## Risks

| What could go wrong                     | What we will do about it                      |
| --------------------------------------- | --------------------------------------------- |
| [e.g. the website changes or blocks us] | [e.g. save sample pages locally to demo from] |
| [e.g. we run out of time]               | [e.g. we will cut feature X first]            |



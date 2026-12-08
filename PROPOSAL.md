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

**One sentence:** FindMate is an intelligent agent that matches lost items with found items using a rule-based matching algorithm.

**Who uses it and why:** University students and staff can use FindMate to recover lost belongings such as books, keys, wallets and bags. Currently, finding lost items through notices and messages is time-consuming. FindMate simplifies this process by identifying and ranking possible matches automatically.





## Agent Design

*What it perceives (input):*
FindMate receives lost and found item reports from university students and staff. The input includes item name, category, description, color, location, and date.

*How it decides (processing):*
The agent processes the submitted information and compares lost item reports with found item reports. It uses keyword matching and similarity scoring to identify and rank possible matches based on item descriptions, categories, locations, and dates.

*What it does (output):*
The agent displays the most relevant matching items and provides their available details. If no suitable match is found, the report remains available for future matching
### Diagram

~~~mermaid
flowchart TD
    A[Start] --> B[Receive Lost or Found Item Report]
    B --> C[Validate and Process Input]
    C --> D[Search Existing Item Reports]
    D --> E[Calculate Similarity Scores]
    E --> F{Match Found?}
    F -->|Yes| G[Rank and Display Matches]
    F -->|No| H[Store Report for Future Matching]
    G --> I[End]
    H --> I
~~~
## Tools and Libraries

| Need | What we will use |
| --- | --- |
| Getting data | Manual user input, CSV files |
| Processing | Python, Pandas, NumPy |
| Decision making | Rule-based matching and similarity scoring |
| Output | Terminal, CSV files |

**How to run it:**

```bash
pip install -r requirements.txt
python main.py
```
## Constraints Check

- [x] Runs from a Python script on a local computer
- [x] Does not use n8n, Zapier, GitHub Actions or a hosting service
- [x] Setup steps will be in the README and `requirements.txt` is included
- [x] No API keys are committed (`.env` is in `.gitignore`, `.env.example` is included)
- [x] Can be shown working in about five minutes

## Plan

| Milestone | Goal | Owner |
| --- | --- | --- |
| 1 | Develop lost and found item reporting and CSV data storage | Abdullah Subhani, Abdul Rehman |
| 2 | Implement rule-based matching and similarity scoring | Umair Bajwa |
| 3 | Implement ranked results, input validation and improve the interface | Sufyan Ashraf, Asma Asghar |
| 4 | Complete README, test on a fresh clone and practice the final demo | Everyone |

## Risks

| What could go wrong | What we will do about it |
| --- | --- |
| Incomplete or incorrect item details | Validate user input and require essential fields |
| Incorrect item matches | Improve similarity scoring and test with sample reports |
| Data loss | Maintain backups of CSV files |
| Limited development time | Prioritize core matching features and postpone optional features |
| Integration issues | Test each module before combining the code |
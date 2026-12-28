# Internship Agent
Finds data and FinTech internships, scores them out of 100 and saves `results.csv`.
It never applies for you. Scores are keyword-based estimates, so read each posting.

## Run
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python agent.py

## Wider search (optional)
Get a free key at developer.adzuna.com, then:

    export ADZUNA_APP_ID=your_id
    export ADZUNA_APP_KEY=your_key

For the weekly GitHub run, add both as repository Actions secrets.

## Customise
Edit `config.json`. The number beside each company is your credibility score (out of 20).
